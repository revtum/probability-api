"""Scores saved picks, and says how much a record can be trusted."""

import math
from enum import StrEnum

from app.calculations.odds import OddsFormat, to_decimal


class PickResult(StrEnum):
    PENDING = "pending"
    WON = "won"
    LOST = "lost"
    # Exactly on the line, so the stake is returned.
    PUSH = "push"
    # The player didn't play, or the game was canceled.
    VOID = "void"


def settle(side: str, line: float, value: int) -> PickResult:
    """Compare a player's real number with the line."""
    if value == line:
        return PickResult.PUSH
    return PickResult.WON if (value > line) == (side == "over") else PickResult.LOST


def profit_per_100(result: PickResult, american_odds: int) -> float:
    """What a bet of 100 made, or lost if negative."""
    if result == PickResult.WON:
        return 100 * (float(to_decimal(OddsFormat.AMERICAN, american_odds)) - 1)
    return -100.0 if result == PickResult.LOST else 0.0


def break_even_rate(american_odds: int) -> float:
    """How often a bet at these odds has to win to not lose money."""
    return 1 / float(to_decimal(OddsFormat.AMERICAN, american_odds))


def accuracy_range(correct: int, count: int) -> tuple[float, float]:
    """Where the true accuracy probably is, 95 times out of 100. Wide when there are few
    picks. This is the Wilson score interval."""
    z = 1.96
    rate = correct / count
    middle = (rate + z**2 / (2 * count)) / (1 + z**2 / count)
    spread = z * math.sqrt(rate * (1 - rate) / count + (z / (2 * count)) ** 2)
    spread /= 1 + z**2 / count
    return max(middle - spread, 0), min(middle + spread, 1)
