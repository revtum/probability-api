"""v2 match endpoints."""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.database import queries
from app.errors import InvalidParameterError
from app.predictions.service import build_current_model
from app.presentation.common import STATUSES, stored_season_type, stored_statuses
from app.presentation.matches import present_match, present_match_detail
from app.providers.base import FINAL, SCHEDULED
from app.routes.dependencies import DatabaseSession, Report
from app.routes.v2.params import MAX_ID, MatchId, MatchParams, NoParams
from app.schemas.v2.common import Item, ItemList, MatchStatus
from app.schemas.v2.matches import MatchDetail, MatchSummary

router = APIRouter(prefix="/matches", tags=["v2 matches"])


@router.get(
    "",
    summary="List matches",
)
def list_matches(
    session: DatabaseSession, params: Annotated[MatchParams, Query()]
) -> ItemList[MatchSummary]:
    """Compact matches for schedules and result lists, oldest first unless sorted.

    For the latest results, use `status=finished&sort=-startsAt`.
    """
    if params.date_from and params.date_to and params.date_from > params.date_to:
        raise InvalidParameterError("dateFrom", "dateFrom must not be after dateTo")
    is_unknown = params.status == MatchStatus.UNKNOWN
    total, games = queries.search_games(
        session,
        season=params.season,
        season_type=stored_season_type(params.stage) if params.stage else None,
        statuses=stored_statuses(params.status) if params.status and not is_unknown else None,
        excluded_statuses=set(STATUSES) if is_unknown else None,
        team_ids={params.team_id} if params.team_id else None,
        date_from=params.date_from,
        date_to=params.date_to,
        newest_first=params.sort == "-startsAt",
        limit=params.page_size,
        offset=params.offset,
    )
    return ItemList(data=[present_match(game) for game in games], meta=params.meta(total))


@router.get(
    "/{matchId}",
    summary="Get one match",
)
def get_match(
    session: DatabaseSession,
    report: Report,
    match_id: MatchId,
    _: Annotated[NoParams, Query()],
) -> Item[MatchDetail]:
    """Everything for a match page: the match, recent form, earlier meetings and, if it
    hasn't been played, a prediction."""
    game = queries.get_game(session, match_id) if 0 < match_id <= MAX_ID else None
    if game is None:
        raise HTTPException(status_code=404, detail=f"No match has the id {match_id}")

    def earlier_games(team_ids: set[int], limit: int):
        _, games = queries.search_games(
            session,
            team_ids=team_ids,
            statuses={FINAL},
            date_to=game.date - dt.timedelta(days=1),
            newest_first=True,
            limit=limit,
        )
        return games

    teams = {game.home_team_id, game.away_team_id}
    # Building ratings takes the most time, so it's skipped when not needed.
    is_scheduled = game.status == SCHEDULED
    current = build_current_model(session, report.settings) if is_scheduled else None
    return Item(
        data=present_match_detail(
            game,
            home_games=earlier_games({game.home_team_id}, limit=5),
            away_games=earlier_games({game.away_team_id}, limit=5),
            # Two teams meet a few times a season, so this is every meeting.
            meetings=earlier_games(teams, limit=1000),
            report=report,
            current=current,
        )
    )
