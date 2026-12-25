"""Projects every player's stats for upcoming games, and for past games so the
projections can be checked."""

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass

from app.calculations.best_bets import POPULAR_STATS, Candidate, rank_best_bets
from app.calculations.lineups import LineupGame, LineupTracker
from app.calculations.player_facts import STATS, Facts, FactsTracker
from app.calculations.player_model import project
from app.calculations.player_stats import Stat, line_chances, starting_line

# Earlier seasons were used to learn the model, so checking them wouldn't be fair.
FIRST_CHECKED_SEASON = 2025
# Injuries make later games guesswork.
DAYS_AHEAD = 14


@dataclass(frozen=True)
class StatsUpdate:
    """Rows for the stat_projections and player_shares tables."""

    projections: list[dict]
    shares: list[dict]


def project_stats(
    finished: list[LineupGame],
    upcoming: list[LineupGame],
    reports: Mapping[dt.date, Mapping[int, str]],
    tracker: LineupTracker,
) -> StatsUpdate:
    """Games must be in date order, and the tracker must have seen every finished game.

    reports has each day's injury report: "out" or "questionable" for each player on it.
    Past games use the report from that morning. Without one, the chance that a player was
    missing comes from how long they had already been away.
    """
    facts = FactsTracker()
    found: list[tuple[LineupGame, int, int, Mapping[Stat, int], Facts]] = []

    def add(game: LineupGame, team_id: int, players: Mapping[int, Mapping[Stat, int]]) -> dict:
        statuses = reports.get(game.date)
        chances = {
            player_id: facts.miss_chance(player_id, statuses)
            for player_id in facts.shares(team_id)
        }
        for player_id, item in facts.facts(game, team_id, players, chances).items():
            found.append((game, team_id, player_id, players[player_id], item))
        return chances

    for game in finished:
        facts.begin_season(game.season)
        if game.season >= FIRST_CHECKED_SEASON:
            add(game, game.home_team_id, {line.player_id: line.stats for line in game.home_players})
            add(game, game.away_team_id, {line.player_id: line.stats for line in game.away_players})
        facts.learn(game)

    shares = []
    last_day = upcoming[0].date + dt.timedelta(days=DAYS_AHEAD) if upcoming else None
    for game in upcoming:
        # Nobody has played yet in a new season, so there is nothing to go on.
        if not finished or game.season != finished[-1].season or game.date > last_day:
            break
        out = {
            player_id
            for player_id, status in reports.get(game.date, {}).items()
            if status == "out"
        }
        for team_id in (game.home_team_id, game.away_team_id):
            expected = tracker.expected_players(team_id, out if reports else None)
            # A traded player is only expected at their newest team.
            players = {item: {} for item in expected if tracker.team_of.get(item) == team_id}
            chances = add(game, team_id, players)
            shares += _share_rows(facts, game, team_id, chances)
        facts.skip(game)

    projections = project([item for *_, item in found])
    return StatsUpdate(
        [
            _row(game, team_id, player_id, stat, actual, item, projections[stat][position])
            for position, (game, team_id, player_id, actual, item) in enumerate(found)
            for stat in STATS
        ],
        shares,
    )


def mark_best_bets(
    rows: list[dict], dates: dict[int, dt.date], injured: set[tuple[int, int]]
) -> None:
    """Fill in best_bet_rank and popular_bet_rank. Players who may not play are left out."""
    points_averages = {
        (row["game_id"], row["player_id"]): row["season_average"]
        for row in rows
        if row["stat"] == Stat.POINTS
    }
    healthy = [row for row in rows if (row["game_id"], row["player_id"]) not in injured]
    popular = [row for row in healthy if row["stat"] in POPULAR_STATS]
    for column, choices in (("best_bet_rank", healthy), ("popular_bet_rank", popular)):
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
            for row in choices
        )
        for position, rank in ranks.items():
            choices[position][column] = rank


def _row(game, team_id, player_id, stat, actual, facts, projection) -> dict:
    average = float(facts.season_average[STATS.index(stat)])
    is_upcoming = stat not in actual
    line = starting_line(average)
    return {
        "game_id": game.game_id,
        "team_id": team_id,
        "player_id": player_id,
        "stat": stat.value,
        "projection": projection.value,
        "season_average": average,
        "season_games": int(facts.season_games),
        "line": line,
        "over_probability": line_chances(stat, projection.value, line).over,
        "minutes_effect": projection.minutes_effect,
        "share_effect": projection.share_effect,
        "best_bet_rank": None,
        "popular_bet_rank": None,
        "opponent_effect": projection.opponent if is_upcoming else None,
        "home_effect": projection.home if is_upcoming else None,
        "rest_effect": projection.rest if is_upcoming else None,
        "teammates_effect": projection.teammates if is_upcoming else None,
        "recent_minutes": float(facts.minutes[1]) if is_upcoming else None,
        "season_minutes": facts.season_minutes if is_upcoming else None,
        "actual": actual.get(stat),
    }


def _share_rows(
    facts: FactsTracker, game: LineupGame, team_id: int, chances: Mapping[int, float]
) -> list[dict]:
    return [
        {
            "game_id": game.game_id,
            "team_id": team_id,
            "player_id": player_id,
            "stat": stat.value,
            "miss_chance": chances[player_id],
            "usual_minutes": facts.usual_minutes(player_id),
            "minutes_share": share.minutes,
            "stat_share": float(share.stats[position]),
        }
        for player_id, share in facts.shares(team_id).items()
        for position, stat in enumerate(STATS)
    ]
