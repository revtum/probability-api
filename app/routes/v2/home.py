"""v2 homepage endpoint."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.database import queries
from app.presentation.common import present_season
from app.presentation.matches import present_match, present_predicted_match
from app.presentation.predictions import present_basis
from app.presentation.teams import present_standings
from app.providers.base import FINAL, SCHEDULED, SeasonType
from app.routes.dependencies import Current, DatabaseSession, Report, Today
from app.routes.v2.params import HomeParams, season_or_latest
from app.schemas.v2.common import Item
from app.schemas.v2.home import HomePage

router = APIRouter(tags=["v2 home"])


@router.get(
    "/home",
    summary="Get the homepage",
)
def get_home(
    session: DatabaseSession,
    report: Report,
    current: Current,
    today: Today,
    params: Annotated[HomeParams, Query()],
) -> Item[HomePage]:
    """Latest results, upcoming matches with predictions, and standings in one request."""
    season = season_or_latest(session, None)
    _, finished = queries.search_games(
        session, statuses={FINAL}, newest_first=True, limit=params.results_limit
    )
    _, upcoming = queries.search_games(
        session, statuses={SCHEDULED}, date_from=today, limit=params.upcoming_limit
    )
    results = queries.list_results(session, season, SeasonType.REGULAR)
    return Item(
        data=HomePage(
            season=present_season(season),
            data_updated_at=queries.last_updated(session),
            latest_results=[present_match(game) for game in finished],
            upcoming_matches=[present_predicted_match(game, current) for game in upcoming],
            prediction_basis=present_basis(report, current),
            standings=present_standings(queries.list_teams(session), results),
        )
    )
