"""Presents predictions and the model behind them."""

from app.calculations import elo
from app.calculations.evaluation import confidence_groups
from app.calculations.odds import fair_odds
from app.database.models import Team
from app.predictions.model_file import ModelReport, ScoreReport
from app.predictions.service import CurrentModel
from app.presentation.common import present_season, team_ref
from app.schemas.v2.predictions import (
    CalibrationGroup,
    CheckedPrediction,
    ConfidenceGroup,
    Matchup,
    ModelEvaluation,
    ModelInfo,
    ModelScores,
    ModelSettings,
    Performance,
    Prediction,
    Basis,
    SeasonTrackRecord,
)

NOTE = (
    "Estimates from past scores, player stats and the latest loaded injury report, not "
    "guarantees. Late lineup changes and rest are not considered."
)


def present_prediction(
    current: CurrentModel, home_id: int, away_id: int, neutral: bool, lineup_edge: float
) -> Prediction:
    chance = current.model.home_win_probability(home_id, away_id, neutral, lineup_edge)
    home_decimal, home_american = fair_odds(chance)
    away_decimal, away_american = fair_odds(1 - chance)
    return Prediction(
        pick="home" if chance >= 0.5 else "away",
        confidence=round(max(chance, 1 - chance), 4),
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
        prediction=present_prediction(
            current, home.id, away.id, neutral, current.matchup_edge(home.id, away.id)
        ),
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
            lineup_weight=settings.lineup_weight,
            lineup_learning_weight=settings.lineup_learning_weight,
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


def present_checked_prediction(prediction: elo.Prediction) -> CheckedPrediction:
    chance = prediction.probability
    picked_home = chance >= 0.5
    return CheckedPrediction(
        pick="home" if picked_home else "away",
        confidence=round(max(chance, 1 - chance), 4),
        home_win_probability=round(chance, 4),
        away_win_probability=round(1 - chance, 4),
        was_correct=picked_home == prediction.home_won,
    )


def present_performance(
    predictions: list[elo.Prediction], available_seasons: list[int]
) -> Performance:
    pairs = [(item.probability, item.home_won) for item in predictions]
    count = len(pairs)
    correct = sum((chance >= 0.5) == home_won for chance, home_won in pairs)
    home_wins = sum(home_won for _, home_won in pairs)
    return Performance(
        available_seasons=[present_season(year) for year in available_seasons],
        games_tested=count,
        correct=correct,
        accuracy=round(correct / count, 4) if count else None,
        home_team_accuracy=round(home_wins / count, 4) if count else None,
        by_confidence=[
            ConfidenceGroup(
                confidence_from=group.low,
                confidence_to=group.high,
                games=group.games,
                correct=group.correct,
                accuracy=round(group.correct / group.games, 4),
                average_confidence=round(group.average_confidence, 4),
            )
            for group in confidence_groups(pairs)
        ],
    )
