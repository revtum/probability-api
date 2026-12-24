"""v2 prediction responses."""

import datetime as dt
from typing import Literal

from pydantic import Field

from app.schemas.v2.common import ApiModel, Season, TeamRef


class Prediction(ApiModel):
    """An estimate for one match. Show predictionBasis near it."""

    pick: Literal["home", "away"] = Field(description="The team more likely to win.")
    confidence: float = Field(description="The picked team's chance, 0.5 to 1.")
    home_win_probability: float = Field(description="0 to 1.")
    away_win_probability: float = Field(description="0 to 1.")
    home_fair_decimal_odds: float = Field(description="Odds with no bookmaker's margin.")
    away_fair_decimal_odds: float
    home_fair_american_odds: int
    away_fair_american_odds: int
    home_rating: float = Field(description="Team strength. The average is 1500.")
    away_rating: float
    home_games_used: int = Field(description="Sample size: the team's past games.")
    away_games_used: int


class CheckedPrediction(ApiModel):
    """A prediction made before a game, compared with its result."""

    pick: Literal["home", "away"]
    confidence: float = Field(description="The picked team's chance, 0.5 to 1.")
    home_win_probability: float
    away_win_probability: float
    was_correct: bool


class ConfidenceGroup(ApiModel):
    """How often picks with similar confidence were right."""

    confidence_from: float
    confidence_to: float
    games: int = Field(description="Sample size.")
    correct: int
    accuracy: float
    average_confidence: float = Field(
        description="A well-judged model has this close to accuracy."
    )


class Performance(ApiModel):
    available_seasons: list[Season] = Field(
        description="Seasons that can be checked fairly, because they weren't used "
        "to choose the model's settings."
    )
    games_tested: int = Field(description="Sample size.")
    correct: int
    accuracy: float | None = Field(description="0 to 1. Null if no games match.")
    home_team_accuracy: float | None = Field(
        description="Score from always picking the home team, for comparison."
    )
    by_confidence: list[ConfidenceGroup]


class SeasonTrackRecord(ApiModel):
    season: Season
    games_tested: int = Field(description="Sample size.")
    accuracy: float = Field(description="Share of winners picked correctly, 0 to 1.")
    baseline_accuracy: float = Field(description="The same, always picking the home team.")


class Basis(ApiModel):
    note: str
    data_through: dt.date = Field(description="Date of the latest result used.")
    games_used: int
    track_record: list[SeasonTrackRecord]


class Matchup(ApiModel):
    home: TeamRef
    away: TeamRef
    is_neutral_venue: bool
    prediction: Prediction
    prediction_basis: Basis


class ModelSettings(ApiModel):
    k_factor: float = Field(description="How far one game can move a rating.")
    home_advantage: float = Field(description="Rating points added for the home team.")
    season_carryover: float = Field(
        description="Share of the gap from average kept between seasons."
    )
    uses_margin_of_victory: bool
    lineup_weight: float = Field(
        description="Rating points for each point of lineup quality above a team's usual, "
        "using only what is known before a match. 0 means players are ignored."
    )
    lineup_learning_weight: float = Field(
        description="The same, when learning from a result, using who really played."
    )


class ModelScores(ApiModel):
    accuracy: float
    log_loss: float = Field(description="Lower is better. Always saying 50% scores 0.693.")
    brier_score: float = Field(description="Lower is better. Always saying 50% scores 0.25.")


class CalibrationGroup(ApiModel):
    """Games given similar chances. A good model has predicted close to actual."""

    probability_from: float
    probability_to: float
    games: int
    average_predicted: float
    actual_win_rate: float


class ModelEvaluation(ApiModel):
    season: Season
    games_tested: int
    model: ModelScores
    baseline: ModelScores = Field(description="Giving every home team the same chance.")
    calibration: list[CalibrationGroup]


class ModelInfo(ApiModel):
    method: str
    settings: ModelSettings
    warm_up_season: Season = Field(description="Used only to build the first ratings.")
    tuning_seasons: list[Season] = Field(description="Used to choose the settings.")
    evaluations: list[ModelEvaluation] = Field(
        description="Seasons that played no part in choosing the settings."
    )
