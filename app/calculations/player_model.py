"""Turns facts about players into projections.

Each stat has a list of weights, learned by app/predictions/train_players.py. A projection
is the exponential of the weighted sum, so each fact raises or lowers it by a percentage.
"""

import math
from dataclasses import dataclass

import numpy as np

from app.calculations.player_facts import FREE_THROWS, SHOTS, STATS, Facts
from app.calculations.player_stats import SETTINGS, Stat

# About 25 minutes, so the minutes facts are near 0 for a typical player.
TYPICAL_MINUTES = 3.2
SCORING = {
    Stat.POINTS,
    Stat.THREES,
    Stat.FIELD_GOALS,
    Stat.FREE_THROWS,
    Stat.POINTS_REBOUNDS_ASSISTS,
    Stat.POINTS_REBOUNDS,
    Stat.POINTS_ASSISTS,
}
SINGLE_STATS = STATS[:9]
# Teams usually play every other day. Rest days are counted in fives, like the feature.
USUAL_REST = 2 / 5


@dataclass(frozen=True)
class PlayerModelProjection:
    value: float
    # How much the logarithm of the projection changes when all of the team's minutes, or all
    # of this stat, go missing. Used to redo projections when somebody is ruled out.
    minutes_effect: float
    share_effect: float
    # How much of the logarithm comes from each of these, compared with an average opponent,
    # no home advantage, normal rest and the teammates who are usually missing.
    opponent: float
    home: float
    rest: float
    teammates: float


class FactsTable:
    """Facts for many players at once, one row each."""

    def __init__(self, rows: list[Facts]) -> None:
        self.columns = {
            name: np.array([getattr(row, name) for row in rows], dtype=float)
            for name in Facts._fields
        }

    def features(self, stat: Stat) -> dict[str, np.ndarray]:
        facts, column = self.columns, STATS.index(stat)
        league = facts["league_rate"]

        def compared(half_life: int, item: int) -> np.ndarray:
            return _log(facts["rates"][:, half_life, item] / np.maximum(league[:, item], 1e-9))

        quick, recent, steady = (_log(facts["minutes"][:, item]) for item in range(3))
        size = recent - TYPICAL_MINUTES
        rate = compared(2, column)
        extra_minutes = facts["missing_minutes"] - facts["usual_missing_minutes"]
        extra_share = facts["missing_share"][:, column] - facts["usual_missing_share"][:, column]
        margin = facts["expected_margin"] / 10
        result = {
            "minutes_quick": quick,
            "minutes_recent": recent,
            "minutes_steady": steady,
            "minutes_recent_squared": recent**2,
            "minutes_last": _log(facts["last_minutes"]),
            "minutes_season": _log(facts["season_minutes"]),
            "minutes_swing": facts["minutes_swing"] / 10,
            "rate_3_games": compared(0, column),
            "rate_8_games": compared(1, column),
            "rate_20_games": rate,
            "rate_60_games": compared(3, column),
            "rate_squared": rate**2,
            "rate_and_minutes": rate * size,
            "season_average": _log(facts["season_average"][:, column] + 0.05),
            "home": facts["is_home"],
            "opponent_slow": _log(facts["opponent_slow"][:, column]),
            "opponent_fast": _log(facts["opponent_fast"][:, column]),
            "back_to_back": facts["back_to_back"],
            "opponent_back_to_back": facts["opponent_back_to_back"],
            "rest_days": facts["rest_days"] / 5,
            "missed_a_game": facts["games_missed"] > 0,
            "games_missed": np.log1p(facts["games_missed"]),
            "long_break": facts["days_since_played"] > 7,
            "missing_minutes": facts["missing_minutes"],
            "extra_missing_minutes": extra_minutes,
            "extra_missing_minutes_and_minutes": extra_minutes * size,
            "extra_missing_share": extra_share,
            "extra_missing_share_and_rate": extra_share * rate,
            "roster_minutes": _log(facts["roster_minutes"] / 240),
            "expected_margin": margin,
            "expected_gap": abs(margin),
            "expected_gap_and_minutes": abs(margin) * size,
            "playoffs": facts["is_playoffs"],
            "playoffs_and_minutes": facts["is_playoffs"] * size,
            "early_season": 1 / facts["season_games"],
        }
        if stat in SCORING:
            for name, item in (("shots", SHOTS), ("free_throws", FREE_THROWS)):
                result[f"{name}_8_games"] = compared(1, item)
                result[f"{name}_60_games"] = compared(3, item)
        for item, other in enumerate(SINGLE_STATS):
            if other != stat:
                result[f"other_{other}"] = compared(2, item)
        return result


def project(rows: list[Facts]) -> dict[Stat, list[PlayerModelProjection]]:
    """One projection per row, for every stat."""
    if not rows:
        return {}
    table = FactsTable(rows)
    result = {}
    for stat, item in SETTINGS.items():
        features = table.features(stat)
        total = item.start + sum(
            item.weights[name] * values for name, values in features.items()
        )
        value = np.exp(np.clip(total, -5, 5))
        size = features["minutes_recent"] - TYPICAL_MINUTES
        minutes_effect = (
            item.weights["missing_minutes"]
            + item.weights["extra_missing_minutes"]
            + item.weights["extra_missing_minutes_and_minutes"] * size
        )
        share_effect = (
            item.weights["extra_missing_share"]
            + item.weights["extra_missing_share_and_rate"] * features["rate_20_games"]
        )
        def effect(*names: str) -> np.ndarray:
            return sum(item.weights[name] * features[name] for name in names)

        numbers = (
            value,
            minutes_effect,
            share_effect,
            effect(
                "opponent_slow",
                "opponent_fast",
                "expected_margin",
                "expected_gap",
                "expected_gap_and_minutes",
            ),
            item.weights["home"] * (features["home"] - 0.5),
            effect(
                "back_to_back",
                "opponent_back_to_back",
                "missed_a_game",
                "games_missed",
                "long_break",
            )
            + item.weights["rest_days"] * (features["rest_days"] - USUAL_REST),
            minutes_effect * features["extra_missing_minutes"]
            + share_effect * features["extra_missing_share"],
        )
        result[stat] = [
            PlayerModelProjection(*row)
            for row in zip(*(column.tolist() for column in numbers), strict=True)
        ]
    return result


def adjust(projection: float, change: float) -> float:
    """Apply a change to the projection's logarithm."""
    return projection * math.exp(change)


def _log(values: np.ndarray) -> np.ndarray:
    return np.log(np.maximum(values, 1e-3))
