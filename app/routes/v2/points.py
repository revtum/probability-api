"""v2 endpoints for player points, over or under a line."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.database import queries
from app.errors import InvalidParameterError
from app.presentation.common import present_season
from app.presentation.points import (
    present_checked_points,
    present_line,
    present_points_performance,
    present_upcoming_points,
)
from app.routes.dependencies import DatabaseSession, Today
from app.routes.v2.params import (
    PointsHistoryParams,
    PointsLineParams,
    PointsPerformanceParams,
    UpcomingPointsParams,
)
from app.schemas.v2.common import Item, ItemList
from app.schemas.v2.points import (
    CheckedPlayerPoints,
    PointsLine,
    PointsPerformance,
    UpcomingPlayerPoints,
)

router = APIRouter(prefix="/predictions/player-points", tags=["v2 player points"])


@router.get(
    "",
    summary="Predict player points",
)
def list_player_points(
    session: DatabaseSession, today: Today, params: Annotated[UpcomingPointsParams, Query()]
) -> ItemList[UpcomingPlayerPoints]:
    """Projected points for the next 14 days, with the chance of going over or under the
    player's own average. Chances assume the player plays.

    Players who are out, or have played too little this season, aren't listed. Use the line
    endpoint for a line from a sportsbook.
    """
    date_from = params.date_from or today
    if params.date_to and date_from > params.date_to:
        raise InvalidParameterError("dateTo", "dateTo must not be before dateFrom")
    total, rows = queries.search_points(
        session,
        finished=False,
        date_from=date_from,
        date_to=params.date_to,
        team_id=params.team_id,
        match_id=params.match_id,
        player=params.player,
        sort=params.sort,
        limit=params.page_size,
        offset=params.offset,
    )
    recent = queries.recent_points(session, {row.projection.player_id for row in rows})
    return ItemList(
        data=[
            present_upcoming_points(row, recent.get(row.projection.player_id, []))
            for row in rows
        ],
        meta=params.meta(total),
    )


@router.get(
    "/line",
    summary="Check any points line",
)
def check_line(
    session: DatabaseSession, params: Annotated[PointsLineParams, Query()]
) -> Item[PointsLine]:
    """The chance of a player going over, under or exactly a line you choose."""
    projection = queries.get_projection(session, params.match_id, params.player_id)
    if projection is None:
        raise HTTPException(
            status_code=404, detail="There is no projection for this player in this match"
        )
    return Item(data=present_line(projection.projected_points, params.line))


@router.get(
    "/history",
    summary="Check past player points",
)
def list_points_history(
    session: DatabaseSession, params: Annotated[PointsHistoryParams, Query()]
) -> ItemList[CheckedPlayerPoints]:
    """Past projections next to the points really scored.

    Each used only earlier games. Seasons used to choose the settings are left out.
    """
    _check_season(session, params.season)
    total, rows = queries.search_points(
        session,
        finished=True,
        season=params.season,
        team_id=params.team_id,
        player=params.player,
        correct=None if params.result is None else params.result == "correct",
        min_confidence=params.min_confidence,
        sort=params.sort,
        limit=params.page_size,
        offset=params.offset,
    )
    return ItemList(data=[present_checked_points(row) for row in rows], meta=params.meta(total))


@router.get(
    "/performance",
    summary="Summarize past player points",
)
def get_points_performance(
    session: DatabaseSession, params: Annotated[PointsPerformanceParams, Query()]
) -> Item[PointsPerformance]:
    """How often picks were right, overall and by confidence.

    The line is each player's season average, because bookmakers' lines aren't available.
    Real lines are harder to beat.
    """
    seasons = _check_season(session, params.season)
    results = queries.list_points_results(session, params.season)
    return Item(data=present_points_performance(results, seasons))


def _check_season(session: DatabaseSession, season: int | None) -> list[int]:
    seasons = queries.points_seasons(session)
    if season is not None and season not in seasons:
        labels = ", ".join(present_season(year).label for year in seasons) or "none yet"
        raise InvalidParameterError(
            "season", f"Player points can only be checked fairly for: {labels}"
        )
    return seasons
