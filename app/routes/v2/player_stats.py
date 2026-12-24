"""v2 endpoints for player stats, over or under a line."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.database import queries
from app.errors import InvalidParameterError
from app.presentation.common import present_season
from app.presentation.player_stats import (
    present_checked_stat,
    present_line,
    present_stats_performance,
    present_upcoming_stat,
)
from app.routes.dependencies import DatabaseSession, Today
from app.routes.v2.params import (
    StatLineParams,
    StatsHistoryParams,
    StatsPerformanceParams,
    UpcomingStatsParams,
)
from app.schemas.v2.common import Item, ItemList
from app.schemas.v2.player_stats import (
    CheckedPlayerStat,
    StatLine,
    StatsPerformance,
    UpcomingPlayerStat,
)

router = APIRouter(prefix="/predictions/player-stats", tags=["v2 player stats"])


@router.get(
    "",
    summary="Predict player stats",
)
def list_player_stats(
    session: DatabaseSession, today: Today, params: Annotated[UpcomingStatsParams, Query()]
) -> ItemList[UpcomingPlayerStat]:
    """Projections for the next 14 days, with the chance of going over or under the
    player's own average. Chances assume the player plays.

    Players who are out, or have played too little this season, aren't listed. Use the line
    endpoint for a line from a sportsbook.
    """
    date_from = params.date_from or today
    if params.date_to and date_from > params.date_to:
        raise InvalidParameterError("dateTo", "dateTo must not be before dateFrom")
    total, rows = queries.search_stats(
        session,
        finished=False,
        stat=params.stat,
        date_from=date_from,
        date_to=params.date_to,
        team_id=params.team_id,
        match_id=params.match_id,
        player=params.player,
        sort=params.sort,
        limit=params.page_size,
        offset=params.offset,
    )
    recent = queries.recent_box_scores(session, {row.projection.player_id for row in rows})
    return ItemList(
        data=[
            present_upcoming_stat(row, recent.get(row.projection.player_id, []))
            for row in rows
        ],
        meta=params.meta(total),
    )


@router.get(
    "/line",
    summary="Check any line",
)
def check_line(
    session: DatabaseSession, params: Annotated[StatLineParams, Query()]
) -> Item[StatLine]:
    """The chance of a player going over, under or exactly a line you choose."""
    projection = queries.get_projection(session, params.match_id, params.player_id, params.stat)
    if projection is None:
        raise HTTPException(
            status_code=404, detail="There is no projection for this player and stat in this match"
        )
    return Item(data=present_line(params.stat, projection.projection, params.line))


@router.get(
    "/history",
    summary="Check past player stats",
)
def list_stats_history(
    session: DatabaseSession, params: Annotated[StatsHistoryParams, Query()]
) -> ItemList[CheckedPlayerStat]:
    """Past projections next to what really happened.

    Each used only earlier games. Seasons used to choose the settings are left out.
    """
    _check_season(session, params.season)
    total, rows = queries.search_stats(
        session,
        finished=True,
        stat=params.stat,
        season=params.season,
        team_id=params.team_id,
        player=params.player,
        correct=None if params.result is None else params.result == "correct",
        min_confidence=params.min_confidence,
        sort=params.sort,
        limit=params.page_size,
        offset=params.offset,
    )
    return ItemList(data=[present_checked_stat(row) for row in rows], meta=params.meta(total))


@router.get(
    "/performance",
    summary="Summarize past player stats",
)
def get_stats_performance(
    session: DatabaseSession, params: Annotated[StatsPerformanceParams, Query()]
) -> Item[StatsPerformance]:
    """How often picks were right for each stat, overall and by confidence.

    The line is each player's season average, because bookmakers' lines aren't available.
    Real lines are harder to beat.
    """
    seasons = _check_season(session, params.season)
    results = queries.list_stat_results(session, params.season)
    return Item(data=present_stats_performance(results, seasons))


def _check_season(session: DatabaseSession, season: int | None) -> list[int]:
    seasons = queries.stat_seasons(session)
    if season is not None and season not in seasons:
        labels = ", ".join(present_season(year).label for year in seasons) or "none yet"
        raise InvalidParameterError(
            "season", f"Player stats can only be checked fairly for: {labels}"
        )
    return seasons
