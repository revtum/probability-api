"""Odds math. Nothing in this file knows about the web.

Every format is first converted to decimal odds, and the other calculations
work from there. Numbers are held as Fraction, which stores exact values such
as 21/11 (like BigDecimal in Java, but for fractions). Rounding only happens
when a result is sent back to the user.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction

MIN_DECIMAL_ODDS = Fraction("1.0001")
MAX_DECIMAL_ODDS = Fraction(1_000_000)
MAX_FRACTIONAL_DENOMINATOR = 100


class OddsFormat(StrEnum):
    DECIMAL = "decimal"
    AMERICAN = "american"
    FRACTIONAL = "fractional"


@dataclass(frozen=True)
class MarginResult:
    margin: Fraction
    fair_probabilities: list[Fraction]


def _exact(value: float) -> Fraction:
    # Going through text turns 2.1 into exactly 21/10. Fraction(2.1) would keep
    # the tiny error that computers make when storing 2.1.
    return Fraction(str(value))


def to_decimal(odds_format: OddsFormat, value: float | str) -> Fraction:
    """Convert odds in any format to decimal odds.

    Decimal odds are the total returned per 1 staked, including the stake.
    Raises ValueError if the odds are not possible.
    """
    if odds_format == OddsFormat.FRACTIONAL:
        decimal_odds = _fractional_to_decimal(value)
    elif isinstance(value, str):
        raise ValueError(f"{odds_format} odds must be a number, not text")
    elif odds_format == OddsFormat.AMERICAN:
        decimal_odds = _american_to_decimal(_exact(value))
    else:
        decimal_odds = _exact(value)

    if not MIN_DECIMAL_ODDS <= decimal_odds <= MAX_DECIMAL_ODDS:
        raise ValueError(
            "odds must be between 1.0001 and 1000000 when written as decimal odds"
        )
    return decimal_odds


def _american_to_decimal(american: Fraction) -> Fraction:
    if abs(american) < 100:
        raise ValueError("american odds must be -100 or lower, or 100 or higher")
    if american > 0:
        return 1 + american / 100
    return 1 + 100 / -american


def _fractional_to_decimal(value: float | str) -> Fraction:
    match = re.fullmatch(r"([0-9]{1,9})/([0-9]{1,9})", str(value))
    if match is None:
        raise ValueError('fractional odds must be text such as "5/2"')
    numerator, denominator = int(match[1]), int(match[2])
    if numerator == 0 or denominator == 0:
        raise ValueError("both parts of fractional odds must be above zero")
    return 1 + Fraction(numerator, denominator)


def to_american(decimal_odds: Fraction) -> Fraction:
    """Even money can be written as +100 or -100; this returns +100."""
    profit = decimal_odds - 1
    return 100 * profit if profit >= 1 else -100 / profit


def to_fractional(decimal_odds: Fraction) -> str:
    """Return the closest fraction with a denominator of 100 or less.

    Profits below 1/100 are the exception. They become 1/n, because rounding
    them to a small denominator could give "0/1".
    """
    profit = decimal_odds - 1
    if profit < Fraction(1, MAX_FRACTIONAL_DENOMINATOR):
        return f"1/{round(1 / profit)}"
    closest = profit.limit_denominator(MAX_FRACTIONAL_DENOMINATOR)
    return f"{closest.numerator}/{closest.denominator}"


def implied_probability(decimal_odds: Fraction) -> Fraction:
    return 1 / decimal_odds


def remove_margin(market: list[Fraction]) -> MarginResult:
    """Remove the bookmaker's margin with the proportional method.

    `market` holds the decimal odds of every possible outcome. Their implied
    probabilities usually total more than 1, and the extra is the margin.
    Dividing each one by the total makes them add up to exactly 1.
    """
    if len(market) < 2:
        raise ValueError("a market needs at least two outcomes")
    probabilities = [implied_probability(odds) for odds in market]
    total = sum(probabilities)
    return MarginResult(
        margin=total - 1,
        fair_probabilities=[probability / total for probability in probabilities],
    )


def fair_odds(probability: float) -> tuple[float, int]:
    """Turn a chance of winning into decimal and American odds with no margin."""
    decimal_odds = 1 / Fraction(probability)
    return round(float(decimal_odds), 3), round(to_american(decimal_odds))


def expected_value(probability: float, decimal_odds: Fraction, stake: float) -> Fraction:
    """Return the average profit (or loss, if negative) per bet.

    This is only as good as the probability it is given.
    """
    if not 0 <= probability <= 1:
        raise ValueError("probability must be between 0 and 1")
    if stake <= 0:
        raise ValueError("stake must be above zero")
    win_chance = _exact(probability)
    exact_stake = _exact(stake)
    profit_if_won = exact_stake * (decimal_odds - 1)
    return win_chance * profit_if_won - (1 - win_chance) * exact_stake
