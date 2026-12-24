"""Tests for the odds math. Expected answers were worked out by hand."""

from fractions import Fraction

import pytest

from app.calculations.odds import (
    OddsFormat,
    expected_value,
    implied_probability,
    remove_margin,
    to_american,
    to_decimal,
    to_fractional,
)


@pytest.mark.parametrize(
    ("odds_format", "value", "expected"),
    [
        (OddsFormat.DECIMAL, 2.5, Fraction(5, 2)),
        (OddsFormat.AMERICAN, 150, Fraction(5, 2)),  # 100 wins 150
        (OddsFormat.AMERICAN, -200, Fraction(3, 2)),  # 200 wins 100
        (OddsFormat.AMERICAN, -110, Fraction(21, 11)),  # 110 wins 100
        (OddsFormat.AMERICAN, 100, Fraction(2)),
        (OddsFormat.AMERICAN, -100, Fraction(2)),
        (OddsFormat.FRACTIONAL, "5/2", Fraction(7, 2)),  # 2 wins 5
        (OddsFormat.FRACTIONAL, "10/11", Fraction(21, 11)),
    ],
)
def test_converts_each_format_to_decimal(odds_format, value, expected):
    assert to_decimal(odds_format, value) == expected


@pytest.mark.parametrize(
    ("odds_format", "value"),
    [
        (OddsFormat.DECIMAL, 1),
        (OddsFormat.DECIMAL, 0.5),
        (OddsFormat.DECIMAL, 1.00001),
        (OddsFormat.DECIMAL, -2),
        (OddsFormat.DECIMAL, 1_000_001),
        (OddsFormat.DECIMAL, float("inf")),
        (OddsFormat.DECIMAL, float("nan")),
        (OddsFormat.DECIMAL, "2.5"),
        (OddsFormat.AMERICAN, 0),
        (OddsFormat.AMERICAN, 99),
        (OddsFormat.AMERICAN, -99),
        (OddsFormat.AMERICAN, "-110"),
        (OddsFormat.FRACTIONAL, 2.5),
        (OddsFormat.FRACTIONAL, "0/1"),
        (OddsFormat.FRACTIONAL, "5/0"),
        (OddsFormat.FRACTIONAL, "-5/2"),
        (OddsFormat.FRACTIONAL, "five/two"),
    ],
)
def test_rejects_impossible_odds(odds_format, value):
    with pytest.raises(ValueError):
        to_decimal(odds_format, value)


@pytest.mark.parametrize(
    ("decimal_odds", "expected"),
    [
        (Fraction(5, 2), 150),
        (Fraction(3, 2), -200),
        (Fraction(21, 11), -110),
        (Fraction(2), 100),
    ],
)
def test_converts_decimal_to_american(decimal_odds, expected):
    assert to_american(decimal_odds) == expected


@pytest.mark.parametrize(
    ("decimal_odds", "expected"),
    [
        (Fraction(7, 2), "5/2"),
        (Fraction(21, 11), "10/11"),
        (Fraction(2), "1/1"),
        (Fraction("1.91"), "91/100"),
        # 1.345 is exactly 269/200; 39/29 is the closest with a denominator <= 100.
        (Fraction("2.345"), "39/29"),
        # Tiny profits must not be rounded down to "0/1".
        (Fraction("1.001"), "1/1000"),
    ],
)
def test_converts_decimal_to_fractional(decimal_odds, expected):
    assert to_fractional(decimal_odds) == expected


def test_implied_probability_is_one_divided_by_decimal_odds():
    assert implied_probability(Fraction(5, 2)) == Fraction(2, 5)


def test_removes_margin_from_even_two_way_market():
    # -110 / -110: each implies 11/21, so the total is 22/21.
    result = remove_margin([Fraction(21, 11), Fraction(21, 11)])

    assert result.margin == Fraction(1, 21)
    assert result.fair_probabilities == [Fraction(1, 2), Fraction(1, 2)]


def test_removes_margin_from_three_way_market():
    # 0.625 + 0.25 + 0.20 = 1.075
    result = remove_margin([Fraction("1.6"), Fraction(4), Fraction(5)])

    assert result.margin == Fraction("0.075")
    assert result.fair_probabilities == [
        Fraction(625, 1075),
        Fraction(250, 1075),
        Fraction(200, 1075),
    ]


def test_margin_is_negative_when_probabilities_total_less_than_one():
    # 0.4 + 0.4 = 0.8
    result = remove_margin([Fraction(5, 2), Fraction(5, 2)])

    assert result.margin == Fraction(-1, 5)
    assert result.fair_probabilities == [Fraction(1, 2), Fraction(1, 2)]


def test_margin_needs_at_least_two_outcomes():
    with pytest.raises(ValueError):
        remove_margin([Fraction(2)])


@pytest.mark.parametrize(
    ("probability", "expected"),
    [
        (0.5, Fraction("0.5")),  # 0.5 * 11 - 0.5 * 10
        (0.4, Fraction("-1.6")),  # 0.4 * 11 - 0.6 * 10
        (0, Fraction(-10)),  # always lose the stake
        (1, Fraction(11)),  # always win the profit
    ],
)
def test_expected_value_at_odds_of_2_10_and_stake_of_10(probability, expected):
    assert expected_value(probability, Fraction("2.1"), 10) == expected


@pytest.mark.parametrize(
    ("probability", "stake"), [(-0.1, 10), (1.1, 10), (0.5, 0), (0.5, -5)]
)
def test_expected_value_rejects_bad_inputs(probability, stake):
    with pytest.raises(ValueError):
        expected_value(probability, Fraction(2), stake)
