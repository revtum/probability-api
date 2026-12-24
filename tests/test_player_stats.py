"""Tests for player stat projections. All players are made up."""

import pytest

from app.calculations.lineups import PlayerLine
from app.calculations.player_stats import (
    SETTINGS,
    Stat,
    StatsModel,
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


def test_chances_match_the_formula_by_hand():
    # With an average of 3 and four times as much spread, the chance of 0 points is
    # (r / (r + 3)) ** r with r = 3 * 3 / (12 - 3) = 1, so 1/4. Then 3/16 for 1 point.
    chances = line_chances(Stat.POINTS, 3, 0.5)

    assert chances.under == pytest.approx(0.25)
    assert line_chances(Stat.POINTS, 3, 1).tie == pytest.approx(3 / 16)


def test_a_higher_line_is_harder_to_beat():
    values = [line_chances(Stat.POINTS, 18, line).over for line in (5.5, 12.5, 17.5, 25.5, 60.5)]

    assert values == sorted(values, reverse=True)
    assert all(0 < value < 1 for value in values)


def test_likely_range_covers_about_eight_in_ten():
    low, high = likely_range(Stat.POINTS, 20)

    inside = line_chances(Stat.POINTS, 20, low - 0.5).over - line_chances(Stat.POINTS, 20, high + 0.5).over
    assert 0.8 <= inside < 0.9
    assert low < 20 < high


def test_starting_line_never_ties():
    assert starting_line(24.3) == 24.5
    assert starting_line(24.0) == 24.5
    assert starting_line(0.2) == 0.5


def side(first, points, minutes=30):
    return [PlayerLine(first + n, minutes, 0, dict.fromkeys(Stat, points)) for n in range(8)]


# Eight players scoring 14 make 112, a typical team score.
def trained(games=12, points=14, minutes=30):
    model = StatsModel()
    for _ in range(games):
        model.learn(2025, 100, side(0, points, minutes), 200, side(50, points))
    return model


def test_projection_follows_the_players_scoring():
    projection = trained().project(0, team_id=100, opponent_id=200, is_home=True)[Stat.POINTS]

    assert projection.season_average == 14
    assert projection.games_played == 12
    assert 13 < projection.value < 15


def test_players_with_little_history_or_few_minutes_have_no_projection():
    assert trained(games=9).project(0, 100, 200, True) == {}
    assert trained(minutes=8).project(0, 100, 200, True) == {}
    assert trained().project(999, 100, 200, True) == {}


def test_a_new_season_needs_five_games_first():
    model = trained()
    for _ in range(4):
        model.learn(2026, 100, side(0, 14), 200, side(50, 14))
    assert model.project(0, 100, 200, True) == {}

    model.learn(2026, 100, side(0, 14), 200, side(50, 14))

    assert model.project(0, 100, 200, True)[Stat.POINTS].games_played == 5


def test_home_players_are_projected_slightly_higher():
    model = trained()

    home, away = (model.project(0, 100, 200, is_home)[Stat.POINTS] for is_home in (True, False))

    assert home.value / away.value == pytest.approx(1.01 / 0.99)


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


def test_every_stat_has_settings_and_a_projection():
    assert set(SETTINGS) == set(Stat)
    assert set(trained().project(0, 100, 200, True)) == set(Stat)


def test_a_stat_nobody_gets_is_projected_at_zero():
    projection = trained(points=0).project(0, 100, 200, True)[Stat.BLOCKS]

    assert projection.value == 0
    assert line_chances(Stat.BLOCKS, projection.value, 0.5).under > 0.95
