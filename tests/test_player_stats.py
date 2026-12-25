"""Tests for player stat projections. All players are made up."""

from dataclasses import replace

import pytest

from app.calculations.player_stats import (
    SETTINGS,
    Stat,
    likely_range,
    line_chances,
    starting_line,
    stat_values,
)


def test_chances_add_up_and_whole_lines_can_tie():
    half = line_chances(Stat.POINTS, 20, 19.5)
    whole = line_chances(Stat.POINTS, 20, 20)

    assert half.over + half.under == pytest.approx(1)
    assert half.tie == 0
    assert whole.over + whole.under + whole.tie == pytest.approx(1)
    assert whole.tie > 0.02
    assert half.over == pytest.approx(whole.over + whole.tie)


def test_chances_match_the_formula_by_hand(monkeypatch):
    settings = replace(SETTINGS[Stat.POINTS], spread_base=3, spread_power=0, trust=1)
    monkeypatch.setitem(SETTINGS, Stat.POINTS, settings)
    # With an average of 3 and four times as much spread, the chance of 0 points is
    # (r / (r + 3)) ** r with r = 3 * 3 / (12 - 3) = 1, so 1/4. Then 3/16 for 1 point.
    assert line_chances(Stat.POINTS, 3, 0.5).under == pytest.approx(0.25)
    assert line_chances(Stat.POINTS, 3, 1).tie == pytest.approx(3 / 16)

    # Less trust pulls odds of 3 to 1 toward even: 3 ** 0.5 = 1.732, and 1.732 / 2.732.
    monkeypatch.setitem(SETTINGS, Stat.POINTS, replace(settings, trust=0.5))
    assert line_chances(Stat.POINTS, 3, 0.5).over == pytest.approx(0.634, abs=0.001)


def test_a_higher_line_is_harder_to_beat():
    values = [line_chances(Stat.POINTS, 18, line).over for line in (5.5, 12.5, 17.5, 25.5, 60.5)]

    assert values == sorted(values, reverse=True)
    assert all(0 < value < 1 for value in values)


def test_likely_range_covers_about_eight_in_ten(monkeypatch):
    # The range uses the real spread, so check it without pulling chances toward 50%.
    monkeypatch.setitem(SETTINGS, Stat.POINTS, replace(SETTINGS[Stat.POINTS], trust=1))
    low, high = likely_range(Stat.POINTS, 20)

    above_low, above_high = (
        line_chances(Stat.POINTS, 20, line).over for line in (low - 0.5, high + 0.5)
    )
    assert 0.8 <= above_low - above_high < 0.9
    assert low < 20 < high


def test_starting_line_never_ties():
    assert starting_line(24.3) == 24.5
    assert starting_line(24.0) == 24.5
    assert starting_line(0.2) == 0.5


def test_every_stat_is_worked_out_from_the_box_score():
    # 4 twos, 3 threes and 5 free throws make 22 points.
    box_score = {
        "points": 22, "field_goals_made": 7, "free_throws_made": 5, "offensive_rebounds": 2,
        "defensive_rebounds": 6, "assists": 9, "steals": 1, "blocks": 3, "turnovers": 4,
    }

    assert stat_values(box_score) == {
        "points": 22, "rebounds": 8, "assists": 9, "threes": 3, "steals": 1, "blocks": 3,
        "turnovers": 4, "fieldGoals": 7, "freeThrows": 5, "pointsReboundsAssists": 39,
        "pointsRebounds": 30, "pointsAssists": 31, "reboundsAssists": 17, "stealsBlocks": 4,
    }


def test_every_stat_has_settings():
    assert set(SETTINGS) == set(Stat)
