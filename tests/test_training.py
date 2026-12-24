import random

import pytest

from app.calculations.elo import EloSettings, FinishedGame
from app.predictions.model_file import load_report
from app.predictions.train import build_report, choose_settings

WEAK = EloSettings(k=0, home_advantage=0, carryover=1, use_margin=False)
LEARNS = EloSettings(k=20, home_advantage=0, carryover=1, use_margin=False)


def made_up_games(seasons, winner=1):
    """Team 1 or 2 always wins, half the time at home. Not real NBA data."""
    games = []
    for season in seasons:
        for number in range(40):
            home, away = (1, 2) if number % 2 else (2, 1)
            home_score, away_score = (110, 100) if home == winner else (100, 110)
            games.append(FinishedGame(season, home, away, home_score, away_score))
    return games


def test_chooses_the_settings_that_predict_best():
    games = made_up_games([2021, 2022, 2023, 2024])

    assert choose_settings(games, [WEAK, LEARNS]) == LEARNS


def test_later_seasons_cannot_influence_the_choice():
    # From 2025 on the other team always wins, which would punish LEARNS.
    games = made_up_games([2021, 2022, 2023, 2024]) + made_up_games([2025, 2026], winner=2)

    assert choose_settings(games, [WEAK, LEARNS]) == LEARNS
    assert choose_settings(made_up_games([2021, 2022, 2023, 2024]), [WEAK, LEARNS]) == LEARNS


def test_report_covers_only_seasons_not_used_for_tuning():
    report = build_report(made_up_games(range(2021, 2027)), LEARNS)

    assert [item.season for item in report.evaluations] == [2025, 2026]
    assert report.tuning_seasons == [2022, 2023, 2024]
    first = report.evaluations[0]
    assert first.model.games == 40
    assert first.model.accuracy == 1.0
    assert first.baseline.accuracy == 0.5
    assert first.model.log_loss < first.baseline.log_loss


def test_missing_seasons_are_an_error():
    with pytest.raises(ValueError, match="2021"):
        choose_settings(made_up_games([2023, 2024]), [LEARNS])


def test_random_results_do_not_look_predictable():
    # Guards against leaks: nothing can predict a coin flip.
    generator = random.Random(1)
    games = [
        FinishedGame(season, *generator.sample(range(30), 2), *generator.sample(range(90, 130), 2))
        for season in range(2021, 2026)
        for _ in range(1230)
    ]

    report = build_report(games, LEARNS)

    assert 0.45 < report.evaluations[0].model.accuracy < 0.55


def test_saved_model_file_is_valid():
    report = load_report()

    assert report.tuning_seasons == [2022, 2023, 2024]
    assert all(item.season > 2024 for item in report.evaluations)
