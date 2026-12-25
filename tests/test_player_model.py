"""Tests for collecting facts and projecting players. All players are made up."""

import datetime as dt

import numpy as np
import pytest

from app.calculations.lineups import LineupGame, LineupTracker, PlayerLine
from app.calculations.player_facts import MISS_CHANCES, STATS, FactsTracker
from app.calculations.player_model import adjust, project
from app.calculations.player_stats import SETTINGS, Stat, stat_values
from app.predictions.train_players import Examples, collect, fit_trust, learn
from app.sync.player_stats import project_stats

START = dt.date(2025, 11, 1)
HOME, AWAY = 100, 200
BOX_SCORE = {
    "points": 14, "field_goals_made": 5, "free_throws_made": 2, "offensive_rebounds": 1,
    "defensive_rebounds": 4, "assists": 3, "steals": 1, "blocks": 1, "turnovers": 2,
}


def line(player, minutes=30, **changes):
    stats = stat_values(BOX_SCORE | changes)
    return PlayerLine(player, minutes, 0, stats, shots=11, free_throws=3)


def side(first, without=(), **changes):
    return [line(n, **changes) for n in range(first, first + 8) if n not in without]


def game(number, home=None, away=None, season=2025, margin=0):
    date = START + dt.timedelta(days=number * 2)
    home, away = home or side(0), away or side(50)
    return LineupGame(number, season, date, HOME, AWAY, home, away, margin)


def trained(games=12, **changes):
    tracker = FactsTracker()
    for number in range(games):
        tracker.begin_season(2025)
        tracker.learn(game(number, side(0, **changes)))
    return tracker


def facts(tracker, missing=None, player=1, number=12, team=HOME):
    return tracker.facts(game(number), team, [player], missing or {}).get(player)


def points(item):
    return project([item])[Stat.POINTS][0].value


def test_a_steady_player_is_projected_near_their_average():
    item = facts(trained())

    assert item.season_average[STATS.index(Stat.POINTS)] == 14
    assert item.season_games == 12
    assert 12 < points(item) < 16


def test_players_with_little_history_or_few_minutes_are_left_out():
    assert facts(trained(games=9)) is None
    assert facts(trained(minutes=8)) is None
    assert facts(trained(), player=999) is None


def test_a_new_season_needs_five_games_first():
    tracker = trained()
    for number in range(20, 24):
        tracker.learn(game(number, season=2026))
    assert facts(tracker, number=24) is None

    tracker.learn(game(24, season=2026))

    assert facts(tracker, number=25).season_games == 5


def test_rest_and_home_court():
    tracker = trained()
    tomorrow = LineupGame(99, 2025, START + dt.timedelta(23), HOME, AWAY, None, None)

    home = tracker.facts(tomorrow, HOME, [1], {})[1]
    away = tracker.facts(tomorrow, AWAY, [51], {})[51]

    assert (home.back_to_back, home.rest_days, home.is_home, away.is_home) == (1, 1, 1, 0)


def test_missing_teammates_leave_more_for_the_others():
    tracker = trained()
    healthy, without = facts(tracker), facts(tracker, {0: 1.0})

    # One of eight equal players is missing, with 30 of the team's 240 minutes.
    assert healthy.missing_minutes == 0
    assert without.missing_minutes == pytest.approx(30 / 240)
    assert without.missing_share[0] == pytest.approx(1 / 8, abs=0.01)
    assert points(without) > points(healthy) * 1.03
    # Nobody counts as their own missing teammate.
    assert facts(tracker, {1: 1.0}).missing_minutes == 0


def test_adjusting_gives_the_same_answer_as_starting_again():
    tracker = trained()
    before = project([facts(tracker)])
    after = project([facts(tracker, {0: 1.0})])
    share = tracker.shares(HOME)[0]

    for position, stat in enumerate(STATS):
        old = before[stat][0]
        change = old.minutes_effect * share.minutes + old.share_effect * share.stats[position]
        assert adjust(old.value, change) == pytest.approx(after[stat][0].value)


def test_the_chance_of_missing_a_game():
    tracker = trained()
    tracker.learn(game(12, side(0, without={3})))

    assert tracker.miss_chance(3, {3: "out"}) == 1
    assert tracker.miss_chance(3, {3: "questionable"}) == 0.5
    # On a report, but not this player: they missed one game, so they may miss another.
    assert tracker.miss_chance(3, {}) == tracker.miss_chance(3, None) == MISS_CHANCES[1]
    assert tracker.miss_chance(1, {}) == 0
    assert tracker.miss_chance(1, None) == MISS_CHANCES[0]


def test_past_projections_never_use_that_game():
    games = [game(number) for number in range(14)]
    changed = [*games[:-1], game(13, side(0, points=50), margin=99)]

    def last_game(items):
        rows = project_stats(items, [], {}, LineupTracker()).projections
        return [row["projection"] for row in rows if row["game_id"] == 13]

    assert last_game(games) == last_game(changed) != []


def test_training_learns_from_the_facts():
    random = np.random.default_rng(1)

    def random_game(number):
        season = 2022 + number // 40
        sides = [
            [line(n, points=int(random.poisson(8 + n % 50)) + 12) for n in range(first, first + 8)]
            for first in (0, 50)
        ]
        return game(number, *sides, season=season)

    examples = collect([random_game(number) for number in range(120)])
    settings, loss, accuracy = learn(examples, Stat.POINTS)

    assert isinstance(examples, Examples)
    assert set(settings.weights) == set(SETTINGS[Stat.POINTS].weights)
    assert 0 < loss < 0.72
    assert 0.4 < accuracy < 1


def test_training_ignores_the_test_seasons():
    training = [game(number, season=2024) for number in range(20)]
    later = [game(number, season=2025) for number in range(20, 40)]

    examples = collect(training + later)

    assert set(examples.season) == {2024}


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("is_home", 0, "home"),
        ("back_to_back", 1, "rest"),
        ("rest_days", 5, "rest"),
        ("missing_minutes", 0.3, "teammates"),
        ("opponent_slow", np.full(len(STATS) + 2, 1.2), "opponent"),
        ("expected_margin", 15, "opponent"),
    ],
)
def test_a_changed_fact_shows_up_in_its_own_reason(field, value, reason):
    before = facts(trained())
    after = before._replace(**{field: value})

    for stat in Stat:
        [old], [new] = project([before])[stat], project([after])[stat]
        change = {
            name: getattr(new, name) - getattr(old, name)
            for name in ("opponent", "home", "rest", "teammates")
        }
        assert change[reason] == pytest.approx(np.log(new.value / old.value), abs=1e-9)
        assert all(abs(change[name]) < 1e-9 for name in change if name != reason)


def test_trust_is_lower_when_the_chances_were_too_sure():
    # 80% chances that happened 70% of the time: log(0.7 / 0.3) / log(0.8 / 0.2) = 0.611.
    happened = np.arange(1000) < 700

    assert fit_trust(np.full(1000, 0.8), happened) == pytest.approx(0.611, abs=0.001)
