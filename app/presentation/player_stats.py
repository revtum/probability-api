"""Presents player stat projections."""

from collections import defaultdict
from typing import Any

from app.calculations.player_stats import (
    Stat,
    likely_range,
    line_chances,
    stat_values,
)
from app.database.models import PlayerGame
from app.database.queries import StatResults, StatRow
from app.presentation.common import present_season, team_ref
from app.schemas.v2.player_stats import (
    CheckedPlayerStat,
    MatchRef,
    PlayerRef,
    StatLine,
    StatPerformance,
    StatRange,
    StatsPerformance,
    UpcomingPlayerStat,
)
from app.schemas.v2.predictions import ConfidenceGroup


def present_upcoming_stat(row: StatRow, recent: list[PlayerGame]) -> UpcomingPlayerStat:
    stat = Stat(row.projection.stat)
    low, high = likely_range(stat, row.projection.projection)
    return UpcomingPlayerStat(
        **_shared_values(row),
        is_questionable=row.is_questionable,
        likely_range=StatRange(low=low, high=high),
        recent_games=[stat_values(vars(game))[stat] for game in recent],
    )


def present_checked_stat(row: StatRow) -> CheckedPlayerStat:
    projection = row.projection
    picked_over = projection.over_probability >= 0.5
    return CheckedPlayerStat(
        **_shared_values(row),
        actual=projection.actual,
        was_correct=picked_over == (projection.actual > projection.line),
    )


def present_line(stat: Stat, projection: float, line: float) -> StatLine:
    chances = line_chances(stat, projection, line)
    return StatLine(
        stat=stat,
        line=line,
        pick="over" if chances.over >= chances.under else "under",
        over_probability=round(chances.over, 4),
        under_probability=round(chances.under, 4),
        tie_probability=round(chances.tie, 4),
        projection=round(projection, 1),
    )


def present_stats_performance(
    results: list[StatResults], seasons: list[int]
) -> StatsPerformance:
    by_stat = defaultdict(list)
    for result in results:
        by_stat[result.stat].append(result)
    return StatsPerformance(
        available_seasons=[present_season(year) for year in seasons],
        stats=[_stat_performance(stat, by_stat[stat]) for stat in Stat if stat in by_stat],
    )


def _stat_performance(stat: Stat, groups: list[StatResults]) -> StatPerformance:
    picks = sum(group.picks for group in groups)
    correct = sum(group.correct for group in groups)
    went_over = sum(group.went_over for group in groups)
    return StatPerformance(
        stat=stat,
        predictions_tested=picks,
        correct=correct,
        accuracy=round(correct / picks, 4),
        simple_accuracy=round(max(went_over, picks - went_over) / picks, 4),
        average_miss=round(sum(group.total_miss for group in groups) / picks, 2),
        season_average_miss=round(
            sum(group.total_average_miss for group in groups) / picks, 2
        ),
        by_confidence=[
            ConfidenceGroup(
                confidence_from=round(0.5 + 0.1 * group.group, 1),
                confidence_to=round(0.6 + 0.1 * group.group, 1),
                games=group.picks,
                correct=group.correct,
                accuracy=round(group.correct / group.picks, 4),
                average_confidence=round(group.total_confidence / group.picks, 4),
            )
            for group in groups
        ],
    )


def _shared_values(row: StatRow) -> dict[str, Any]:
    projection, game = row.projection, row.game
    is_home = projection.team_id == game.home_team_id
    over = round(projection.over_probability, 4)
    under = round(1 - projection.over_probability, 4)
    return {
        "stat": projection.stat,
        "player": PlayerRef(id=projection.player_id, name=row.player_name),
        "match": MatchRef(id=game.id, game_date=game.date, starts_at=game.start_time),
        "team": team_ref(game.home_team if is_home else game.away_team),
        "opponent": team_ref(game.away_team if is_home else game.home_team),
        "is_home": is_home,
        "projection": round(projection.projection, 1),
        "season_average": round(projection.season_average, 1),
        "season_games": projection.season_games,
        "line": projection.line,
        "pick": "over" if projection.over_probability >= 0.5 else "under",
        "confidence": max(over, under),
        "over_probability": over,
        "under_probability": under,
    }
