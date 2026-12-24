"""The shape of the JSON that comes out of the prediction endpoints."""

import datetime as dt

from pydantic import BaseModel, Field

from app.schemas.nba import TeamSummary


class TeamPrediction(BaseModel):
    team: TeamSummary
    win_probability: float
    fair_decimal_odds: float = Field(description="Odds with no bookmaker's margin.")
    fair_american_odds: int
    rating: float = Field(description="The team's strength. The average is 1500.")
    games_used: int = Field(description="Sample size: this team's past games.")


class TrackRecord(BaseModel):
    season: int
    games: int = Field(description="Sample size: games the model was tested on.")
    accuracy: float = Field(description="Share of winners picked correctly.")
    baseline_accuracy: float = Field(description="The same, always picking the home team.")


class PredictionBasis(BaseModel):
    note: str = (
        "Estimates from past scores, player stats and the latest loaded injury report, "
        "not guarantees. Late lineup changes and rest are not considered."
    )
    data_through: dt.date = Field(description="Date of the latest game used.")
    games_used: int
    track_record: list[TrackRecord] = Field(
        description="Results on seasons not used to choose the model's settings."
    )


class MatchupPrediction(BaseModel):
    home: TeamPrediction
    away: TeamPrediction
    basis: PredictionBasis


class GamePrediction(BaseModel):
    game_id: int
    date: dt.date
    start_time: dt.datetime | None
    home: TeamPrediction
    away: TeamPrediction


class UpcomingPredictions(BaseModel):
    basis: PredictionBasis
    predictions: list[GamePrediction]
