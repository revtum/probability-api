"""Tests for the rating model. Expected answers were worked out by hand."""

from dataclasses import replace

import pytest

from app.calculations.elo import EloModel, EloSettings, FinishedGame, replay

SIMPLE = EloSettings(k=20, home_advantage=0, carryover=0.75, use_margin=False)


def result(home=1, away=2, home_score=110, away_score=100, season=2024, neutral=False):
    return FinishedGame(season, home, away, home_score, away_score, neutral)


def test_equal_teams_without_home_advantage_are_even():
    assert EloModel(SIMPLE).home_win_probability(1, 2) == 0.5


def test_400_points_ahead_means_ten_to_one():
    model = EloModel(SIMPLE)
    model.ratings = {1: 1900.0, 2: 1500.0}

    assert model.home_win_probability(1, 2) == pytest.approx(10 / 11)


def test_home_advantage_helps_the_home_team_except_on_neutral_courts():
    model = EloModel(replace(SIMPLE, home_advantage=100))

    # 1 / (1 + 10 ** -0.25)
    assert model.home_win_probability(1, 2) == pytest.approx(0.640065, abs=1e-6)
    assert model.home_win_probability(1, 2, neutral=True) == 0.5


def test_winner_gains_exactly_what_the_loser_loses():
    model = EloModel(SIMPLE)

    model.update(result())

    # The win was a 50% chance, so the change is 20 * (1 - 0.5).
    assert model.ratings == {1: 1510.0, 2: 1490.0}


def test_away_win_moves_ratings_the_other_way():
    model = EloModel(SIMPLE)

    model.update(result(home_score=90, away_score=100))

    assert model.ratings == {1: 1490.0, 2: 1510.0}


def test_bigger_wins_move_ratings_more():
    model = EloModel(replace(SIMPLE, use_margin=True))

    model.update(result(home_score=110, away_score=100))

    # 10 * ln(10 + 1) * 2.2 / 2.2
    assert model.ratings[1] == pytest.approx(1523.97895, abs=1e-5)


def test_new_season_pulls_ratings_toward_average_once():
    model = EloModel(SIMPLE)
    model.begin_season(2023)
    model.ratings = {1: 1600.0, 2: 1400.0}

    model.begin_season(2024)
    model.begin_season(2024)

    assert model.ratings == {1: 1575.0, 2: 1425.0}


def test_replay_predicts_each_game_before_learning_its_result():
    games = [result(), result()]
    changed = [result(), result(home_score=90, away_score=100)]

    _, predictions = replay(games, SIMPLE)
    _, changed_predictions = replay(changed, SIMPLE)

    assert predictions[0].probability == 0.5
    assert predictions[1].probability > 0.5
    # Changing a result must not change the prediction made before it.
    assert changed_predictions[1].probability == predictions[1].probability
    assert [item.home_won for item in changed_predictions] == [True, False]
