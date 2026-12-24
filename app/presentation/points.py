"""Presents player points projections."""

from typing import Any

from app.calculations.evaluation import confidence_groups
from app.calculations.points import likely_range, line_chances
from app.database.queries import PointsRow
from app.presentation.common import present_season, team_ref
from app.schemas.v2.points import (
    CheckedPlayerPoints,
    MatchRef,
    PlayerRef,
    PointsLine,
    PointsPerformance,
    PointsRange,
    UpcomingPlayerPoints,
)
from app.schemas.v2.predictions import ConfidenceGroup


def present_upcoming_points(row: PointsRow, recent_points: list[int]) -> UpcomingPlayerPoints:
    low, high = likely_range(row.projection.projected_points)
    return UpcomingPlayerPoints(
        **_shared_values(row),
        is_questionable=row.is_questionable,
        likely_range=PointsRange(low=low, high=high),
        recent_points=recent_points,
    )


def present_checked_points(row: PointsRow) -> CheckedPlayerPoints:
    projection = row.projection
    picked_over = projection.over_probability >= 0.5
    return CheckedPlayerPoints(
        **_shared_values(row),
        actual_points=row.actual_points,
        was_correct=picked_over == (row.actual_points > projection.line),
    )


def present_line(projected_points: float, line: float) -> PointsLine:
    chances = line_chances(projected_points, line)
    return PointsLine(
        line=line,
        pick="over" if chances.over >= chances.under else "under",
        over_probability=round(chances.over, 4),
        under_probability=round(chances.under, 4),
        tie_probability=round(chances.tie, 4),
        projected_points=round(projected_points, 1),
    )


def present_points_performance(
    results: list[tuple[float, float, int, float, float]], seasons: list[int]
) -> PointsPerformance:
    """Each result is (chance of over, line, points scored, projection, season average)."""
    pairs = [(chance, points > line) for chance, line, points, _, _ in results]
    count = len(pairs)
    correct = sum((chance >= 0.5) == over for chance, over in pairs)

    def average_miss(column: int) -> float | None:
        if not count:
            return None
        return round(sum(abs(row[2] - row[column]) for row in results) / count, 2)

    return PointsPerformance(
        available_seasons=[present_season(year) for year in seasons],
        predictions_tested=count,
        correct=correct,
        accuracy=round(correct / count, 4) if count else None,
        average_miss=average_miss(3),
        season_average_miss=average_miss(4),
        by_confidence=[
            ConfidenceGroup(
                confidence_from=group.low,
                confidence_to=group.high,
                games=group.games,
                correct=group.correct,
                accuracy=round(group.correct / group.games, 4),
                average_confidence=round(group.average_confidence, 4),
            )
            for group in confidence_groups(pairs)
        ],
    )


def _shared_values(row: PointsRow) -> dict[str, Any]:
    projection, game = row.projection, row.game
    is_home = projection.team_id == game.home_team_id
    over = round(projection.over_probability, 4)
    under = round(1 - projection.over_probability, 4)
    return {
        "player": PlayerRef(id=projection.player_id, name=row.player_name),
        "match": MatchRef(id=game.id, game_date=game.date, starts_at=game.start_time),
        "team": team_ref(game.home_team if is_home else game.away_team),
        "opponent": team_ref(game.away_team if is_home else game.home_team),
        "is_home": is_home,
        "projected_points": round(projection.projected_points, 1),
        "season_average": round(projection.season_average, 1),
        "season_games": projection.season_games,
        "line": projection.line,
        "pick": "over" if projection.over_probability >= 0.5 else "under",
        "confidence": max(over, under),
        "over_probability": over,
        "under_probability": under,
    }
