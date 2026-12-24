"""NBA prediction endpoints."""

import datetime as dt
from fractions import Fraction
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query

from app.calculations.odds import to_american
from app.database import queries
from app.database.models import Team
from app.predictions.model_file import ModelReport, load_report
from app.predictions.service import CurrentModel, NoGamesError, build_current_model
from app.providers.base import SeasonType
from app.routes.nba import DatabaseSession
from app.schemas.nba import TeamSummary
from app.schemas.predictions import (
    GamePrediction,
    MatchupPrediction,
    PredictionBasis,
    TeamPrediction,
    TrackRecord,
    UpcomingPredictions,
)

router = APIRouter(prefix="/v1/nba/predictions", tags=["nba predictions"])

Report = Annotated[ModelReport, Depends(load_report)]
TeamId = Annotated[int, Query(ge=1, le=2_147_483_647)]


def get_current_model(session: DatabaseSession, report: Report) -> CurrentModel:
    try:
        return build_current_model(session, report.settings)
    except NoGamesError:
        raise HTTPException(
            status_code=503, detail="No finished games are loaded yet"
        ) from None


Current = Annotated[CurrentModel, Depends(get_current_model)]


@router.get("")
def predict_matchup(
    session: DatabaseSession,
    report: Report,
    current: Current,
    home_team_id: TeamId,
    away_team_id: TeamId,
    neutral: bool = False,
) -> MatchupPrediction:
    """Estimate each team's chance of winning if they played now."""
    if home_team_id == away_team_id:
        raise HTTPException(status_code=422, detail="Choose two different teams")
    home = queries.get_team(session, home_team_id)
    away = queries.get_team(session, away_team_id)
    if home is None or away is None:
        raise HTTPException(status_code=404, detail="No team has this id")
    home_prediction, away_prediction = _predict(current, home, away, neutral)
    return MatchupPrediction(
        home=home_prediction, away=away_prediction, basis=_basis(report, current)
    )


@router.get("/upcoming")
def predict_upcoming(
    session: DatabaseSession,
    report: Report,
    current: Current,
    start_date: Annotated[
        dt.date | None, Query(description="Defaults to today in New York.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
) -> UpcomingPredictions:
    """Predict scheduled games, soonest first, as of the last load."""
    start = start_date or dt.datetime.now(ZoneInfo("America/New_York")).date()
    predictions = []
    for game in queries.list_scheduled_games(session, start, limit):
        current.model.begin_season(game.season)
        home, away = _predict(
            current, game.home_team, game.away_team, game.season_type == SeasonType.CUP
        )
        predictions.append(
            GamePrediction(
                game_id=game.id,
                date=game.date,
                start_time=game.start_time,
                home=home,
                away=away,
            )
        )
    return UpcomingPredictions(basis=_basis(report, current), predictions=predictions)


@router.get("/model")
def get_model(report: Report) -> ModelReport:
    """How the model was set up, and how well it did on seasons it hadn't seen."""
    return report


def _predict(
    current: CurrentModel, home: Team, away: Team, neutral: bool
) -> tuple[TeamPrediction, TeamPrediction]:
    chance = current.model.home_win_probability(home.id, away.id, neutral)
    return (
        _team_prediction(current, home, chance),
        _team_prediction(current, away, 1 - chance),
    )


def _team_prediction(current: CurrentModel, team: Team, chance: float) -> TeamPrediction:
    return TeamPrediction(
        team=TeamSummary.model_validate(team),
        win_probability=round(chance, 4),
        fair_decimal_odds=round(1 / chance, 3),
        fair_american_odds=round(to_american(1 / Fraction(chance))),
        rating=round(current.model.rating(team.id), 1),
        games_used=current.games_by_team[team.id],
    )


def _basis(report: ModelReport, current: CurrentModel) -> PredictionBasis:
    return PredictionBasis(
        data_through=current.data_through,
        games_used=current.games_used,
        track_record=[
            TrackRecord(
                season=item.season,
                games=item.model.games,
                accuracy=item.model.accuracy,
                baseline_accuracy=item.baseline.accuracy,
            )
            for item in report.evaluations
        ],
    )
