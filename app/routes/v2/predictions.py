"""v2 prediction endpoints. Predictions for scheduled matches are in /home and /matches/{id}."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.errors import InvalidParameterError
from app.presentation.predictions import present_matchup, present_model
from app.routes.dependencies import Current, DatabaseSession, Report
from app.routes.v2.params import MatchupParams, NoParams, find_team
from app.schemas.v2.common import Item
from app.schemas.v2.predictions import Matchup, ModelInfo

router = APIRouter(prefix="/predictions", tags=["v2 predictions"])


@router.get(
    "/matchup",
    summary="Predict any matchup",
)
def get_matchup(
    session: DatabaseSession,
    report: Report,
    current: Current,
    params: Annotated[MatchupParams, Query()],
) -> Item[Matchup]:
    """Estimate who would win if two teams played now, even if no match is scheduled."""
    if params.home_team_id == params.away_team_id:
        raise InvalidParameterError("awayTeamId", "Choose two different teams")
    home = find_team(session, params.home_team_id)
    away = find_team(session, params.away_team_id)
    return Item(data=present_matchup(report, current, home, away, params.neutral_venue))


@router.get(
    "/model",
    summary="Get the model's test results",
)
def get_model(report: Report, _: Annotated[NoParams, Query()]) -> Item[ModelInfo]:
    """How the prediction model works and how well it did on seasons it hadn't seen."""
    return Item(data=present_model(report))
