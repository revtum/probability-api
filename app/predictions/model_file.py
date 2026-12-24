"""Reads and writes model.json: the chosen settings and how well they did.

The file is saved in Git, so changes to the model and its scores can be seen.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

from app.calculations.elo import EloSettings

MODEL_PATH = Path(__file__).with_name("model.json")


class ScoreReport(BaseModel):
    games: int = Field(description="Sample size: finished games scored.")
    accuracy: float = Field(description="Share of winners picked correctly, 0 to 1.")
    log_loss: float = Field(description="Lower is better. Always saying 50% scores 0.693.")
    brier_score: float = Field(description="Lower is better. Always saying 50% scores 0.25.")


class CalibrationReport(BaseModel):
    """If the model is honest, average_predicted and actual are close."""

    low: float
    high: float
    games: int
    average_predicted: float
    actual: float


class SeasonEvaluation(BaseModel):
    season: int
    model: ScoreReport
    baseline: ScoreReport = Field(
        description="Giving every home team the same chance, for comparison."
    )
    calibration: list[CalibrationReport]


class ModelReport(BaseModel):
    method: str
    settings: EloSettings
    warm_up_season: int = Field(description="Used only to build the first ratings.")
    tuning_seasons: list[int] = Field(description="Used to choose the settings.")
    baseline_home_chance: float
    evaluations: list[SeasonEvaluation] = Field(
        description="Seasons that played no part in choosing the settings."
    )


@lru_cache
def load_report() -> ModelReport:
    return ModelReport.model_validate_json(MODEL_PATH.read_text(encoding="utf-8"))


def save_report(report: ModelReport) -> None:
    MODEL_PATH.write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n"
    )
