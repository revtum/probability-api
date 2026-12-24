"""Chooses the model's settings, then scores it on seasons it hasn't seen.

Run with: .venv\\Scripts\\python -m app.predictions.train

2021-22 builds the first ratings, the next three seasons choose the settings, and
everything after that is only for testing. Don't add the test seasons to the tuning
seasons to get a better score: the score would stop meaning anything.
"""

import sys
from dataclasses import asdict
from itertools import product

from sqlalchemy.orm import Session

from app.calculations.elo import EloSettings, FinishedGame, replay
from app.calculations.evaluation import Scores, calibration, score_predictions
from app.database.connection import get_engine
from app.database.queries import list_finished_games
from app.predictions.model_file import (
    CalibrationReport,
    ModelReport,
    ScoreReport,
    SeasonEvaluation,
    save_report,
)

WARM_UP_SEASON = 2021
TUNING_SEASONS = (2022, 2023, 2024)

# (lineup_weight, lineup_learning_weight). (0, 0) means ignoring players.
LINEUP_OPTIONS = [(0, 0), *product((200, 300, 400), (200, 300))]
CANDIDATES = [
    EloSettings(k, home_advantage, carryover, use_margin, *lineup)
    for k, home_advantage, carryover, use_margin, lineup in product(
        (6, 8, 10, 13),
        (40, 50, 60),
        (0.5, 0.6, 0.7, 0.8),
        (False, True),
        LINEUP_OPTIONS,
    )
]


def choose_settings(
    games: list[FinishedGame], candidates: list[EloSettings]
) -> EloSettings:
    """Pick the settings with the lowest log loss on the tuning seasons."""
    # Later games are removed first, so they can't affect the choice.
    usable = [game for game in games if WARM_UP_SEASON <= game.season <= max(TUNING_SEASONS)]
    missing = {WARM_UP_SEASON, *TUNING_SEASONS} - {game.season for game in usable}
    if missing:
        raise ValueError(f"these seasons are not loaded: {sorted(missing)}")

    def tuning_loss(settings: EloSettings) -> float:
        _, predictions = replay(usable, settings)
        return score_predictions(
            [(p.probability, p.home_won) for p in predictions if p.season in TUNING_SEASONS]
        ).log_loss

    return min(candidates, key=tuning_loss)


def build_report(games: list[FinishedGame], settings: EloSettings) -> ModelReport:
    games = [game for game in games if game.season >= WARM_UP_SEASON]
    _, predictions = replay(games, settings)
    tuning_results = [p.home_won for p in predictions if p.season in TUNING_SEASONS]
    home_chance = sum(tuning_results) / len(tuning_results)

    evaluations = []
    for season in sorted({p.season for p in predictions if p.season > max(TUNING_SEASONS)}):
        results = [(p.probability, p.home_won) for p in predictions if p.season == season]
        evaluations.append(
            SeasonEvaluation(
                season=season,
                model=_score_report(score_predictions(results)),
                baseline=_score_report(
                    score_predictions([(home_chance, won) for _, won in results])
                ),
                calibration=[
                    CalibrationReport(
                        **asdict(group)
                        | {
                            "average_predicted": round(group.average_predicted, 4),
                            "actual": round(group.actual, 4),
                        }
                    )
                    for group in calibration(results)
                ],
            )
        )
    return ModelReport(
        method="Elo ratings adjusted for available players",
        settings=settings,
        warm_up_season=WARM_UP_SEASON,
        tuning_seasons=list(TUNING_SEASONS),
        baseline_home_chance=round(home_chance, 4),
        evaluations=evaluations,
    )


def _score_report(scores: Scores) -> ScoreReport:
    return ScoreReport(
        games=scores.games,
        accuracy=round(scores.accuracy, 4),
        log_loss=round(scores.log_loss, 4),
        brier_score=round(scores.brier_score, 4),
    )


def main() -> int:
    with Session(get_engine()) as session:
        games = list_finished_games(session)
    try:
        settings = choose_settings(games, CANDIDATES)
    except ValueError as error:
        print(f"Stopped: {error}")
        return 1
    report = build_report(games, settings)
    save_report(report)

    print(f"Chosen from {len(CANDIDATES)} options: {settings}")
    for item in report.evaluations:
        print(f"{item.season}-{(item.season + 1) % 100:02}, {item.model.games} unseen games")
        for name, scores in (("model", item.model), ("baseline", item.baseline)):
            print(
                f"  {name:<9} accuracy {scores.accuracy:.1%}  "
                f"log loss {scores.log_loss:.4f}  Brier {scores.brier_score:.4f}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
