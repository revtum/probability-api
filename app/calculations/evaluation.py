"""Measures how good win probabilities are, by comparing them with real results.

Each prediction is (chance given to the home team, whether the home team won).
"""

import math
from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class Scores:
    games: int
    # Share of games where the team given the better chance won.
    accuracy: float
    # Both measure how far the probabilities were from the results. Lower is
    # better. Always saying 50% scores 0.693 and 0.25.
    log_loss: float
    brier_score: float


@dataclass(frozen=True)
class CalibrationGroup:
    """Games given similar chances. Good models have predicted close to actual."""

    low: float
    high: float
    games: int
    average_predicted: float
    actual: float


@dataclass(frozen=True)
class ConfidenceGroup:
    """Games where the picked team was given a similar chance."""

    low: float
    high: float
    games: int
    correct: int
    average_confidence: float


def score_predictions(predictions: list[tuple[float, bool]]) -> Scores:
    if not predictions:
        raise ValueError("there are no predictions to score")
    count = len(predictions)
    correct = sum((chance >= 0.5) == won for chance, won in predictions)
    log_loss = -sum(math.log(chance if won else 1 - chance) for chance, won in predictions)
    brier = sum((chance - won) ** 2 for chance, won in predictions)
    return Scores(
        games=count,
        accuracy=correct / count,
        log_loss=log_loss / count,
        brier_score=brier / count,
    )


def calibration(predictions: list[tuple[float, bool]]) -> list[CalibrationGroup]:
    """Group predictions into 0-10%, 10-20% and so on, leaving out empty groups."""
    groups: dict[int, list[tuple[float, bool]]] = defaultdict(list)
    for chance, won in predictions:
        groups[min(int(chance * 10), 9)].append((chance, won))
    return [
        CalibrationGroup(
            low=index / 10,
            high=(index + 1) / 10,
            games=len(group),
            average_predicted=sum(chance for chance, _ in group) / len(group),
            actual=sum(won for _, won in group) / len(group),
        )
        for index, group in sorted(groups.items())
    ]


def confidence_groups(predictions: list[tuple[float, bool]]) -> list[ConfidenceGroup]:
    """Like calibration, but from the picked team's side: 50-60%, 60-70% and so on."""
    picks = [
        (max(chance, 1 - chance), (chance >= 0.5) == home_won)
        for chance, home_won in predictions
    ]
    return [
        ConfidenceGroup(
            low=group.low,
            high=group.high,
            games=group.games,
            correct=round(group.actual * group.games),
            average_confidence=group.average_predicted,
        )
        for group in calibration(picks)
    ]
