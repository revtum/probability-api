from datetime import date

from app.calculations.team_stats import GameResult, games_behind, results_by_team, summarize


def result(number, home, away, home_score, away_score):
    return GameResult(number, date(2025, 1, number), home, away, home_score, away_score)


# Team 1: win at home 110-100, loss away 90-100, win away 105-95, win at home 120-80.
RESULTS = [
    result(1, 1, 2, 110, 100),
    result(2, 2, 1, 100, 90),
    result(3, 3, 1, 95, 105),
    result(4, 1, 3, 120, 80),
]


def test_summary_worked_out_by_hand():
    stats = summarize(results_by_team(RESULTS)[1])

    assert (stats.overall.wins, stats.overall.losses) == (3, 1)
    assert (stats.home.wins, stats.home.losses) == (2, 0)
    assert (stats.away.wins, stats.away.losses) == (1, 1)
    assert stats.points_per_game == 106.25  # (110 + 90 + 105 + 120) / 4
    assert stats.points_allowed_per_game == 93.75  # (100 + 100 + 95 + 80) / 4
    assert stats.point_difference == 12.5
    assert stats.streak == 2


def test_losing_streak_is_negative():
    assert summarize(results_by_team(RESULTS)[3]).streak == -2


def test_last_ten_ignores_older_games():
    results = [result(day, 1, 2, 90, 100) for day in range(1, 4)]
    results += [result(day, 1, 2, 100, 90) for day in range(4, 14)]

    stats = summarize(results_by_team(results)[1])

    assert (stats.last_ten.wins, stats.last_ten.losses) == (10, 0)
    assert stats.overall.losses == 3


def test_no_games_has_no_averages():
    stats = summarize([])

    assert stats.overall.games_played == 0
    assert stats.points_per_game is None
    assert stats.streak == 0


def test_games_behind():
    # Leader 20-5. A 17-8 team is ((20 - 17) + (8 - 5)) / 2 = 3 games behind.
    leader = summarize([]).overall.__class__(wins=20, losses=5)
    team = leader.__class__(wins=17, losses=8)

    assert games_behind(leader, team) == 3.0
    assert games_behind(leader, leader) == 0.0
