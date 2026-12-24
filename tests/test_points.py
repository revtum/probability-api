"""Tests for player points projections. All players are made up."""

import pytest

from app.calculations.lineups import PlayerLine
from app.calculations.points import PointsModel, likely_range, line_chances, starting_line


def test_chances_add_up_and_whole_lines_can_tie():
    half = line_chances(20, 19.5)
    whole = line_chances(20, 20)

    assert half.over + half.under == pytest.approx(1)
    assert half.tie == 0
    assert whole.over + whole.under + whole.tie == pytest.approx(1)
    assert whole.tie > 0.02
    assert half.over == pytest.approx(whole.over + whole.tie)


def test_chances_match_the_formula_by_hand():
    # With an average of 3 and four times as much spread, the chance of 0 points is
    # (r / (r + 3)) ** r with r = 3 * 3 / (12 - 3) = 1, so 1/4. Then 3/16 for 1 point.
    chances = line_chances(3, 0.5)

    assert chances.under == pytest.approx(0.25)
    assert line_chances(3, 1).tie == pytest.approx(3 / 16)


def test_a_higher_line_is_harder_to_beat():
    values = [line_chances(18, line).over for line in (5.5, 12.5, 17.5, 25.5, 60.5)]

    assert values == sorted(values, reverse=True)
    assert all(0 < value < 1 for value in values)


def test_likely_range_covers_about_eight_in_ten():
    low, high = likely_range(20)

    inside = line_chances(20, low - 0.5).over - line_chances(20, high + 0.5).over
    assert 0.8 <= inside < 0.9
    assert low < 20 < high


def test_starting_line_never_ties():
    assert starting_line(24.3) == 24.5
    assert starting_line(24.0) == 24.5
    assert starting_line(0.2) == 0.5


def side(first, points, minutes=30):
    return [PlayerLine(first + n, minutes, 0, points) for n in range(8)]


# Eight players scoring 14 make 112, a typical team score.
def trained(games=12, points=14, minutes=30):
    model = PointsModel()
    for _ in range(games):
        model.learn(2025, 100, side(0, points, minutes), 112, 200, side(50, points), 112)
    return model


def test_projection_follows_the_players_scoring():
    projection = trained().project(0, team_id=100, opponent_id=200, is_home=True)

    assert projection.season_average == 14
    assert projection.games_played == 12
    assert 13 < projection.points < 15


def test_players_with_little_history_or_few_minutes_have_no_projection():
    assert trained(games=9).project(0, 100, 200, True) is None
    assert trained(minutes=8).project(0, 100, 200, True) is None
    assert trained().project(999, 100, 200, True) is None


def test_a_new_season_needs_five_games_first():
    model = trained()
    for _ in range(4):
        model.learn(2026, 100, side(0, 14), 112, 200, side(50, 14), 112)
    assert model.project(0, 100, 200, True) is None

    model.learn(2026, 100, side(0, 14), 112, 200, side(50, 14), 112)

    assert model.project(0, 100, 200, True).games_played == 5


def test_home_players_are_projected_slightly_higher():
    model = trained()

    home, away = (model.project(0, 100, 200, is_home) for is_home in (True, False))

    assert home.points / away.points == pytest.approx(1.01 / 0.99)
