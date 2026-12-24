"""NBA prediction endpoints."""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.calculations.odds import fair_odds
from app.database import queries
from app.database.models import Team
from app.predictions.model_file import ModelReport
from app.predictions.service import CurrentModel
from app.providers.base import SeasonType
from app.routes.dependencies import Current, DatabaseSession, Report, Today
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

TeamId = Annotated[int, Query(ge=1, le=2_147_483_647)]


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
    home_prediction, away_prediction = _predict(
        current, home, away, neutral, current.matchup_edge(home.id, away.id)
    )
    return MatchupPrediction(
        home=home_prediction, away=away_prediction, basis=_basis(report, current)
    )


@router.get("/upcoming")
def predict_upcoming(
    session: DatabaseSession,
    report: Report,
    current: Current,
    today: Today,
    start_date: Annotated[
        dt.date | None, Query(description="Defaults to today in New York.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
) -> UpcomingPredictions:
    """Predict scheduled games, soonest first, as of the last load."""
    predictions = []
    for game in queries.list_scheduled_games(session, start_date or today, limit):
        current.model.begin_season(game.season)
        home, away = _predict(
            current,
            game.home_team,
            game.away_team,
            game.season_type == SeasonType.CUP,
            current.lineup_edges.get(game.id, 0),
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
    current: CurrentModel, home: Team, away: Team, neutral: bool, lineup_edge: float
) -> tuple[TeamPrediction, TeamPrediction]:
    chance = current.model.home_win_probability(home.id, away.id, neutral, lineup_edge)
    return (
        _team_prediction(current, home, chance),
        _team_prediction(current, away, 1 - chance),
    )


def _team_prediction(current: CurrentModel, team: Team, chance: float) -> TeamPrediction:
    decimal_odds, american_odds = fair_odds(chance)
    return TeamPrediction(
        team=TeamSummary.model_validate(team),
        win_probability=round(chance, 4),
        fair_decimal_odds=decimal_odds,
        fair_american_odds=american_odds,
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
