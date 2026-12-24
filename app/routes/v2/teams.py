"""v2 team, standings and analytics endpoints."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.calculations.team_stats import results_by_team
from app.database import queries
from app.presentation.common import present_season, stored_season_type
from app.presentation.teams import (
    present_analytics,
    present_standings,
    present_team,
    present_team_profile,
)
from app.providers.base import FINAL, SCHEDULED, SeasonType
from app.routes.dependencies import Current, DatabaseSession, Today
from app.routes.v2.params import (
    AnalyticsParams,
    SeasonParams,
    TeamId,
    TeamListParams,
    find_team,
    season_or_latest,
)
from app.schemas.v2.common import Item, ItemList
from app.schemas.v2.teams import AnalyticsReport, Standings, TeamProfile, TeamOverview

router = APIRouter()


@router.get(
    "/teams",
    summary="List teams",
    tags=["v2 teams"],
)
def list_teams(
    session: DatabaseSession, params: Annotated[TeamListParams, Query()]
) -> ItemList[TeamOverview]:
    """Compact teams in alphabetical order, for menus and team pickers."""
    teams = [
        team
        for team in queries.list_teams(session)
        if params.conference is None or team.conference == params.conference
    ]
    page = teams[params.offset : params.offset + params.page_size]
    return ItemList(data=[present_team(team) for team in page], meta=params.meta(len(teams)))


@router.get(
    "/teams/{teamId}",
    summary="Get one team",
    tags=["v2 teams"],
)
def get_team(
    session: DatabaseSession,
    current: Current,
    today: Today,
    team_id: TeamId,
    params: Annotated[SeasonParams, Query()],
) -> Item[TeamProfile]:
    """Everything for a team page: record, home and away split, scoring, recent form,
    current rating and next match."""
    team = find_team(session, team_id)
    season = season_or_latest(session, params.season)
    results = queries.list_results(session, season, SeasonType.REGULAR)
    _, recent = queries.search_games(
        session, team_ids={team_id}, season=season, statuses={FINAL}, newest_first=True, limit=5
    )
    _, upcoming = queries.search_games(
        session, team_ids={team_id}, statuses={SCHEDULED}, date_from=today, limit=1
    )
    return Item(
        data=present_team_profile(
            team,
            season,
            games=results_by_team(results).get(team_id, []),
            recent_games=recent,
            next_game=upcoming[0] if upcoming else None,
            current=current,
        )
    )


@router.get(
    "/standings",
    summary="Get the standings",
    tags=["v2 teams"],
)
def get_standings(
    session: DatabaseSession, params: Annotated[SeasonParams, Query()]
) -> Item[Standings]:
    """Regular-season tables for each conference.

    Teams with equal records are sorted by point difference. The NBA uses other
    tiebreakers, so those teams can be in a different order from the official table.
    """
    season = season_or_latest(session, params.season)
    results = queries.list_results(session, season, SeasonType.REGULAR)
    conferences = present_standings(queries.list_teams(session), results)
    return Item(data=Standings(season=present_season(season), conferences=conferences))


@router.get(
    "/analytics/teams",
    summary="Compare teams",
    tags=["v2 analytics"],
)
def get_team_analytics(
    session: DatabaseSession, current: Current, params: Annotated[AnalyticsParams, Query()]
) -> Item[AnalyticsReport]:
    """League averages and one row of statistics per team, for dashboards and charts.

    Only teams that played in the chosen season and stage are included.
    """
    season = season_or_latest(session, params.season)
    results = queries.list_results(session, season, stored_season_type(params.stage))
    return Item(
        data=present_analytics(
            queries.list_teams(session), results, season, params.stage, current, params.sort
        )
    )
