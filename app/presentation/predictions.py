"""Presents predictions and the model behind them."""

from app.calculations.odds import fair_odds
from app.database.models import Team
from app.predictions.model_file import ModelReport, ScoreReport
from app.predictions.service import CurrentModel
from app.presentation.common import present_season, team_ref
from app.schemas.v2.predictions import (
    CalibrationGroup,
    Matchup,
    ModelEvaluation,
    ModelInfo,
    ModelScores,
    ModelSettings,
    Prediction,
    Basis,
    SeasonTrackRecord,
)

NOTE = (
    "Estimates from past scores only, not guarantees. "
    "Injuries, rest and trades are not considered."
)


def present_prediction(
    current: CurrentModel, home_id: int, away_id: int, neutral: bool
) -> Prediction:
    chance = current.model.home_win_probability(home_id, away_id, neutral)
    home_decimal, home_american = fair_odds(chance)
    away_decimal, away_american = fair_odds(1 - chance)
    return Prediction(
        home_win_probability=round(chance, 4),
        away_win_probability=round(1 - chance, 4),
        home_fair_decimal_odds=home_decimal,
        away_fair_decimal_odds=away_decimal,
        home_fair_american_odds=home_american,
        away_fair_american_odds=away_american,
        home_rating=round(current.model.rating(home_id), 1),
        away_rating=round(current.model.rating(away_id), 1),
        home_games_used=current.games_by_team[home_id],
        away_games_used=current.games_by_team[away_id],
    )


def present_basis(report: ModelReport, current: CurrentModel) -> Basis:
    return Basis(
        note=NOTE,
        data_through=current.data_through,
        games_used=current.games_used,
        track_record=[
            SeasonTrackRecord(
                season=present_season(item.season),
                games_tested=item.model.games,
                accuracy=item.model.accuracy,
                baseline_accuracy=item.baseline.accuracy,
            )
            for item in report.evaluations
        ],
    )


def present_matchup(
    report: ModelReport, current: CurrentModel, home: Team, away: Team, neutral: bool
) -> Matchup:
    return Matchup(
        home=team_ref(home),
        away=team_ref(away),
        is_neutral_venue=neutral,
        prediction=present_prediction(current, home.id, away.id, neutral),
        prediction_basis=present_basis(report, current),
    )


def present_model(report: ModelReport) -> ModelInfo:
    settings = report.settings
    return ModelInfo(
        method=report.method,
        settings=ModelSettings(
            k_factor=settings.k,
            home_advantage=settings.home_advantage,
            season_carryover=settings.carryover,
            uses_margin_of_victory=settings.use_margin,
        ),
        warm_up_season=present_season(report.warm_up_season),
        tuning_seasons=[present_season(year) for year in report.tuning_seasons],
        evaluations=[
            ModelEvaluation(
                season=present_season(item.season),
                games_tested=item.model.games,
                model=_scores(item.model),
                baseline=_scores(item.baseline),
                calibration=[
                    CalibrationGroup(
                        probability_from=group.low,
                        probability_to=group.high,
                        games=group.games,
                        average_predicted=group.average_predicted,
                        actual_win_rate=group.actual,
                    )
                    for group in item.calibration
                ],
            )
            for item in report.evaluations
        ],
    )


def _scores(scores: ScoreReport) -> ModelScores:
    return ModelScores(
        accuracy=scores.accuracy, log_loss=scores.log_loss, brier_score=scores.brier_score
    )
