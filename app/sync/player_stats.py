"""Projects every player's stats for upcoming games, and for past games so the
projections can be checked."""

import datetime as dt
from collections.abc import Iterator

from app.calculations.best_bets import Candidate, rank_best_bets
from app.calculations.lineups import LineupGame, LineupTracker
from app.calculations.player_stats import Stat, StatsModel, line_chances, starting_line

# Earlier seasons were used to choose the settings, so checking them wouldn't be fair.
FIRST_CHECKED_SEASON = 2025
# Injuries make later games guesswork.
DAYS_AHEAD = 14


def project_stats(
    finished: list[LineupGame],
    upcoming: list[LineupGame],
    out_by_date: dict[dt.date, set[int]],
    tracker: LineupTracker,
) -> Iterator[dict]:
    """Give rows for the stat_projections table. Games must be in date order, and the
    tracker must have seen every finished game."""
    model = StatsModel()
    for game in finished:
        model.begin_season(game.season)
        if game.season >= FIRST_CHECKED_SEASON:
            for team_id, opponent_id, lines in (
                (game.home_team_id, game.away_team_id, game.home_players),
                (game.away_team_id, game.home_team_id, game.away_players),
            ):
                for line in lines:
                    yield from _rows(
                        model, game, team_id, opponent_id, line.player_id, line.stats
                    )
        model.learn(
            game.season,
            game.home_team_id,
            game.home_players,
            game.away_team_id,
            game.away_players,
        )

    if not finished or not upcoming:
        return
    last_day = upcoming[0].date + dt.timedelta(days=DAYS_AHEAD)
    for game in upcoming:
        # Nobody has played yet in a new season, so there is nothing to go on.
        if game.season != finished[-1].season or game.date > last_day:
            break
        for team_id, opponent_id in (
            (game.home_team_id, game.away_team_id),
            (game.away_team_id, game.home_team_id),
        ):
            for player_id in tracker.expected_players(team_id, out_by_date.get(game.date)):
                # A traded player is only expected at their newest team.
                if tracker.team_of.get(player_id) == team_id:
                    yield from _rows(model, game, team_id, opponent_id, player_id, {})


def mark_best_bets(
    rows: list[dict], dates: dict[int, dt.date], injured: set[tuple[int, int]]
) -> None:
    """Fill in best_bet_rank. Players who may not play are left out."""
    points_averages = {
        (row["game_id"], row["player_id"]): row["season_average"]
        for row in rows
        if row["stat"] == Stat.POINTS
    }
    healthy = [row for row in rows if (row["game_id"], row["player_id"]) not in injured]
    ranks = rank_best_bets(
        Candidate(
            date=dates[row["game_id"]],
            player_id=row["player_id"],
            stat=row["stat"],
            season_average=row["season_average"],
            line=row["line"],
            over_probability=row["over_probability"],
            season_games=row["season_games"],
            points_average=points_averages[row["game_id"], row["player_id"]],
        )
        for row in healthy
    )
    for position, rank in ranks.items():
        healthy[position]["best_bet_rank"] = rank


def _rows(
    model: StatsModel,
    game: LineupGame,
    team_id: int,
    opponent_id: int,
    player_id: int,
    actual: dict,
) -> Iterator[dict]:
    is_home = team_id == game.home_team_id
    projections = model.project(player_id, team_id, opponent_id, is_home)
    for stat, projection in projections.items():
        line = starting_line(projection.season_average)
        yield {
            "game_id": game.game_id,
            "team_id": team_id,
            "player_id": player_id,
            "stat": stat.value,
            "projection": projection.value,
            "season_average": projection.season_average,
            "season_games": projection.games_played,
            "line": line,
            "over_probability": line_chances(stat, projection.value, line).over,
            "best_bet_rank": None,
            "actual": actual.get(stat),
        }
