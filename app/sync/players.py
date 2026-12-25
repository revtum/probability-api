"""Loads player stats and injury reports, then works out every game's lineups.

Run with: .venv\\Scripts\\python -m app.sync.players
Or choose seasons by the year they started: ... -m app.sync.players 2025 2026
"""

import argparse
import datetime as dt
import sys
from collections import defaultdict
from dataclasses import dataclass
from itertools import batched

from sqlalchemy import delete, insert, select
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.calculations.lineups import (
    LineupChange,
    LineupGame,
    LineupTracker,
    PlayerLine,
    impact,
    lineup_changes,
)
from app.calculations.player_stats import stat_values
from app.database.connection import get_engine
from app.database.models import (
    Absence,
    Game,
    InjuryReport,
    Lineup,
    LineupPlayer,
    Player,
    PlayerGame,
    PlayerShare,
    StatProjection,
    Team,
)
from app.database.queries import store_stat_records
from app.providers.base import FINAL, OUT, SCHEDULED, PlayerProvider, ProviderError, SeasonType
from app.providers.sportsdataverse import SportsDataverseClient
from app.sync.player_stats import DAYS_AHEAD, mark_best_bets, project_stats

# Injuries are only listed for games this soon, because later ones are guesswork.
DAYS_OF_ABSENCES = 14
IMPACT_STATS = (
    "points",
    "field_goals_made",
    "field_goals_attempted",
    "free_throws_made",
    "free_throws_attempted",
    "offensive_rebounds",
    "defensive_rebounds",
    "assists",
    "steals",
    "blocks",
    "turnovers",
    "fouls",
    "plus_minus",
)


@dataclass(frozen=True)
class PlayerSyncResult:
    player_games: int
    games: int
    # Finished games without matching player stats.
    games_without_stats: int
    injuries: int


def sync_players(session: Session, provider: PlayerProvider, season: int) -> PlayerSyncResult:
    """Replace one season's player stats and injury reports, all in one transaction."""
    stats = provider.fetch_player_games(season)
    injuries = provider.fetch_injuries(season)
    names = {row.player_provider_id: row.player_name for row in [*stats, *injuries]}
    players = _save_players(session, provider.name, names)

    # Games are matched by date and team, then checked by score.
    sides = {}
    games = session.scalars(select(Game).where(Game.season == season, Game.status == FINAL)).all()
    teams = dict(session.execute(select(Team.id, Team.abbreviation)).all())
    for game in games:
        sides[game.date, teams[game.home_team_id]] = (game, game.home_team_id, game.home_score)
        sides[game.date, teams[game.away_team_id]] = (game, game.away_team_id, game.away_score)

    rows = {}
    for row in stats:
        game, team_id, score = sides.get((row.date, row.team), (None, None, None))
        if game is not None and score == row.team_score:
            player_id = players[row.player_provider_id]
            rows[game.id, player_id] = {
                "game_id": game.id,
                "team_id": team_id,
                "player_id": player_id,
                **row.stats,
            }

    game_ids = select(Game.id).where(Game.season == season)
    session.execute(delete(PlayerGame).where(PlayerGame.game_id.in_(game_ids)))
    _insert(session, PlayerGame, list(rows.values()))
    if injuries:
        dates = {row.date for row in injuries}
        session.execute(delete(InjuryReport).where(InjuryReport.date.in_(dates)))
        _insert(
            session,
            InjuryReport,
            [
                {
                    "date": row.date,
                    "player_id": players[row.player_provider_id],
                    "status": row.status,
                    "reason": row.reason,
                    "return_date": row.return_date,
                }
                for row in injuries
            ],
        )
    session.commit()
    matched = {game_id for game_id, _ in rows}
    return PlayerSyncResult(len(rows), len(games), len(games) - len(matched), len(injuries))


def _save_players(
    session: Session, provider_name: str, names: dict[str, str]
) -> dict[str, int]:
    rows = {
        player.provider_id: player
        for player in session.scalars(select(Player).where(Player.provider == provider_name))
    }
    for provider_id, name in names.items():
        if provider_id not in rows:
            rows[provider_id] = Player(provider=provider_name, provider_id=provider_id)
            session.add(rows[provider_id])
        rows[provider_id].name = name
    session.flush()
    return {provider_id: player.id for provider_id, player in rows.items()}


def load_games(session: Session) -> tuple[list[LineupGame], list[LineupGame]]:
    """Finished games with player stats, then scheduled ones, both in date order."""
    lines = _player_lines(session)
    games = session.execute(
        select(
            Game.id,
            Game.season,
            Game.date,
            Game.home_team_id,
            Game.away_team_id,
            Game.status,
            Game.season_type,
            Game.home_score - Game.away_score,
        )
        .where(Game.status.in_((FINAL, SCHEDULED)))
        .order_by(Game.date, Game.id)
    )
    finished, upcoming = [], []
    for game_id, season, date, home, away, status, season_type, margin in games:
        is_playoffs = season_type == SeasonType.PLAYOFFS
        home_lines, away_lines = lines.get((game_id, home)), lines.get((game_id, away))
        if status == SCHEDULED:
            home_lines = away_lines = None
        elif not home_lines or not away_lines:
            continue
        (upcoming if status == SCHEDULED else finished).append(
            LineupGame(
                game_id, season, date, home, away, home_lines, away_lines, margin or 0, is_playoffs
            )
        )
    return finished, upcoming


def update_lineups(session: Session) -> int:
    """Work out the lineups and stat projections again. Takes under a minute."""
    finished, upcoming = load_games(session)
    reports: dict[dt.date, dict[int, InjuryReport]] = defaultdict(dict)
    for report in session.scalars(select(InjuryReport)):
        reports[report.date][report.player_id] = report

    tracker = LineupTracker()
    out_by_date = {
        date: {player for player, row in rows.items() if row.status == OUT}
        for date, rows in reports.items()
    }
    changes = lineup_changes(finished, out_by_date, tracker)
    statuses = {
        date: {player: row.status for player, row in rows.items()}
        for date, rows in reports.items()
    }

    # Every scheduled game uses the newest report. Later ones leave out players who are
    # expected back by then.
    absences = []
    if reports:
        newest = max(reports)
        latest = reports[newest]
        upcoming = [game for game in upcoming if game.date >= newest]
        out_by_date = {
            game.date: {
                player for player, row in latest.items() if _is_out(row, newest, game.date)
            }
            for game in upcoming
        }
        statuses |= {
            game.date: {
                player: row.status
                for player, row in latest.items()
                if row.status != OUT or _is_out(row, newest, game.date)
            }
            for game in upcoming
        }
        if upcoming and finished and upcoming[0].season == finished[-1].season:
            absences = _list_absences(upcoming, latest, newest, tracker)
    stats = project_stats(finished, upcoming, statuses, tracker)
    mark_best_bets(
        stats.projections,
        {game.game_id: game.date for game in [*finished, *upcoming]},
        {(row["game_id"], row["player_id"]) for row in absences},
    )
    next_changes = lineup_changes(upcoming, out_by_date if reports else {}, tracker)
    changes |= next_changes

    session.execute(delete(Lineup))
    session.execute(delete(LineupPlayer))
    session.execute(delete(Absence))
    session.execute(delete(StatProjection))
    session.execute(delete(PlayerShare))
    _insert(
        session,
        Lineup,
        [
            {
                "game_id": game.game_id,
                "team_id": team_id,
                "change_before": before,
                "change_played": played,
            }
            for game in [*finished, *upcoming]
            for change in [changes[game.game_id]]
            for team_id, before, played in (
                (game.home_team_id, change.home_before, change.home_played),
                (game.away_team_id, change.away_before, change.away_played),
            )
        ],
    )
    _insert(session, LineupPlayer, _lineup_players(upcoming, next_changes, tracker))
    _insert(session, Absence, absences)
    _insert(session, StatProjection, stats.projections)
    _insert(session, PlayerShare, stats.shares)
    store_stat_records(session)
    session.commit()
    return len(changes)


def _lineup_players(
    upcoming: list[LineupGame], changes: dict[int, LineupChange], tracker: LineupTracker
) -> list[dict]:
    """Everyone on both teams' rosters, for as many days as there are projections."""
    rows = []
    last_day = upcoming[0].date + dt.timedelta(days=DAYS_AHEAD) if upcoming else None
    for game in upcoming:
        if game.date > last_day:
            break
        change = changes[game.game_id]
        expected = {*change.home_expected, *change.away_expected}
        rows += [
            {
                "game_id": game.game_id,
                "team_id": team_id,
                "player_id": player_id,
                "usual_minutes": tracker.ratings.usual_minutes(player_id),
                "rating": tracker.ratings.rating(player_id),
                "is_expected": player_id in expected,
            }
            for player_id, team_id in tracker.team_of.items()
            if team_id in (game.home_team_id, game.away_team_id)
        ]
    return rows


def _player_lines(session: Session) -> dict[tuple[int, int], list[PlayerLine]]:
    lines = defaultdict(list)
    columns = [getattr(PlayerGame, name) for name in IMPACT_STATS]
    rows = session.execute(
        select(
            PlayerGame.game_id,
            PlayerGame.team_id,
            PlayerGame.player_id,
            PlayerGame.minutes,
            *columns,
        ).order_by(PlayerGame.id)
    )
    for game_id, team_id, player_id, minutes, *stats in rows:
        box_score = dict(zip(IMPACT_STATS, stats, strict=True))
        value = impact(**box_score)
        lines[game_id, team_id].append(
            PlayerLine(
                player_id,
                minutes,
                value,
                stat_values(box_score),
                box_score["field_goals_attempted"],
                box_score["free_throws_attempted"],
            )
        )
    return lines


def _is_out(row: InjuryReport, report_date: dt.date, game_date: dt.date) -> bool:
    if row.status != OUT:
        return False
    is_back = row.return_date is not None and row.return_date <= game_date
    return game_date == report_date or not is_back


def _list_absences(
    upcoming: list[LineupGame],
    latest: dict[int, InjuryReport],
    report_date: dt.date,
    tracker: LineupTracker,
) -> list[dict]:
    absences = []
    for game in upcoming:
        if (game.date - report_date).days > DAYS_OF_ABSENCES:
            break
        for player_id, row in latest.items():
            team_id = tracker.team_of.get(player_id)
            if team_id not in (game.home_team_id, game.away_team_id):
                continue
            if row.status == OUT and not _is_out(row, report_date, game.date):
                continue
            absences.append(
                {
                    "game_id": game.game_id,
                    "team_id": team_id,
                    "player_id": player_id,
                    "status": row.status,
                    "reason": row.reason,
                    "usual_minutes": round(tracker.ratings.usual_minutes(player_id), 1),
                    "report_date": report_date,
                }
            )
    return absences


def _insert(session: Session, table: type, rows: list[dict]) -> None:
    if rows and session.get_bind().dialect.name == "postgresql":
        # PostgreSQL's bulk copy is many times faster for hundreds of thousands of rows.
        columns = ", ".join(rows[0])
        connection = session.connection().connection.driver_connection
        with connection.cursor() as cursor:
            with cursor.copy(f"COPY {table.__tablename__} ({columns}) FROM STDIN") as copy:
                for row in rows:
                    copy.write_row(tuple(row.values()))
        return
    for batch in batched(rows, 5000):
        session.execute(insert(table), list(batch))


def main() -> int:
    parser = argparse.ArgumentParser(description="Load player stats and injury reports.")
    parser.add_argument(
        "seasons",
        nargs="*",
        type=int,
        help="years the seasons started (default: every season with loaded games)",
    )
    chosen = parser.parse_args().seasons
    return run(chosen)


def run(chosen: list[int]) -> int:
    provider = SportsDataverseClient()
    try:
        with Session(get_engine()) as session:
            loaded = list(session.scalars(select(Game.season).distinct().order_by(Game.season)))
            session.execute(select(Player.id).limit(1))
            session.rollback()
            missing = set(chosen) - set(loaded)
            if missing or not loaded:
                print(f"Load these games first with app.sync.nba: {sorted(missing) or 'any'}")
                return 1
            for season in chosen or loaded:
                result = sync_players(session, provider, season)
                print(
                    f"{season}-{(season + 1) % 100:02}: {result.player_games:,} player lines, "
                    f"{result.injuries:,} injury reports. "
                    f"{result.games_without_stats} of {result.games:,} games have no stats",
                    flush=True,
                )
            print(f"Lineups worked out for {update_lineups(session):,} games")
    except ProviderError as error:
        print(f"Stopped: {error}")
        return 1
    except OperationalError:
        print("Stopped: can't reach the database. Is Docker running?")
        return 1
    except ProgrammingError:
        print("Stopped: tables are missing. Run: .venv\\Scripts\\python -m alembic upgrade head")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
