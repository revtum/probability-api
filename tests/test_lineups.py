"""Tests for player ratings and lineup changes. All players are made up."""

import datetime as dt
from dataclasses import replace

import pytest

from app.calculations.elo import EloModel, EloSettings, FinishedGame, replay
from app.calculations.lineups import LineupGame, PlayerLine, impact, lineup_changes

START = dt.date(2025, 11, 1)
STAR, HELPERS = 1, [2, 3, 4, 5, 6]
OTHERS = [11, 12, 13, 14, 15, 16]


def test_impact_worked_out_by_hand():
    stats = dict(
        points=20, field_goals_made=8, field_goals_attempted=15, free_throws_made=2,
        free_throws_attempted=4, offensive_rebounds=1, defensive_rebounds=5, assists=4,
        steals=1, blocks=2, turnovers=3, fouls=2, plus_minus=10,
    )

    # 20 - .7*7 - .3*8 - .4*2 + .7*1 + .3*5 + 1 + .7*4 + .7*2 - .4*2 - 3 + .3*10
    assert impact(**stats) == pytest.approx(18.5)


def lines(star_plays):
    players = [STAR, *HELPERS] if star_plays else HELPERS
    minutes = 240 / len(players)
    return [PlayerLine(i, minutes, minutes * (1.0 if i == STAR else 0.3)) for i in players]


def played(number, star_plays=True, season=2025):
    others = [PlayerLine(i, 40, 12) for i in OTHERS]
    day = START + dt.timedelta(number * 2)
    return LineupGame(number, season, day, 100, 200, lines(star_plays), others)


def scheduled(number):
    return LineupGame(number, 2025, START + dt.timedelta(number * 2), 100, 200, None, None)


GAMES = [played(number) for number in range(12)]


def test_a_missing_star_weakens_the_team():
    without = lineup_changes([*GAMES, played(12, star_plays=False)], {})[12]
    complete = lineup_changes([*GAMES, played(12)], {})[12]

    assert without.home_played < complete.home_played - 0.1
    # Nobody could tell from the last game, where the star played.
    assert without.home_before == complete.home_before
    assert without.away_played == complete.away_played


def test_without_a_report_the_last_games_players_are_expected():
    without = lineup_changes([*GAMES, played(12, star_plays=False), scheduled(13)], {})[13]
    complete = lineup_changes([*GAMES, played(12), scheduled(13)], {})[13]

    assert without.home_before < complete.home_before - 0.1
    assert without.home_played is None


def test_an_injury_report_is_used_when_there_is_one():
    game = scheduled(12)

    out = lineup_changes([*GAMES, game], {game.date: {STAR}})[12]
    healthy = lineup_changes([*GAMES, game], {game.date: set()})[12]

    assert out.home_before < healthy.home_before - 0.1
    # Everyone played last time, so a clean report changes nothing.
    assert healthy == lineup_changes([*GAMES, game], {})[12]


def test_a_player_back_from_injury_is_expected_again():
    away = [played(number, star_plays=False) for number in range(12, 26)]
    reports = {game.date: {STAR} for game in away}
    game = scheduled(26)

    back = lineup_changes([*GAMES, *away, game], {**reports, game.date: set()})[26]
    still_out = lineup_changes([*GAMES, *away, game], {**reports, game.date: {STAR}})[26]

    assert back.home_before > still_out.home_before + 0.1


def test_changes_only_use_earlier_games():
    same_start = [*GAMES, played(12)]
    different_end = [*GAMES, played(12, star_plays=False)]

    first, second = lineup_changes(same_start, {}), lineup_changes(different_end, {})

    assert [first[n] for n in range(12)] == [second[n] for n in range(12)]
    assert first[12].home_before == second[12].home_before


def test_first_games_have_no_information():
    changes = lineup_changes([played(0)], {})

    assert (changes[0].home_before, changes[0].home_played) == (None, None)


SETTINGS = EloSettings(
    k=20, home_advantage=0, carryover=1, use_margin=False,
    lineup_weight=300, lineup_learning_weight=100,
)


def test_lineups_move_the_chance():
    chance = EloModel(SETTINGS).home_win_probability(1, 2, lineup_edge=-0.5)

    # 300 * -0.5 = 150 rating points behind.
    assert chance == pytest.approx(1 / (1 + 10 ** (150 / 400)))


def test_predictions_use_what_was_known_before_and_learning_uses_who_played():
    game = FinishedGame(2025, 1, 2, 110, 100, lineup_edge_before=0.0, lineup_edge_played=-1.0)

    model, [prediction] = replay([game], SETTINGS)

    assert prediction.probability == 0.5
    # Winning without the star was only expected 36% of the time, so it teaches more.
    expected = 1 / (1 + 10 ** (100 / 400))
    assert model.rating(1) == pytest.approx(1500 + 20 * (1 - expected))
    surprise = replace(game, lineup_edge_played=1.0)
    assert replay([surprise], SETTINGS)[0].rating(1) < model.rating(1)
