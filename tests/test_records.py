from app.calculations.records import calculate_record


def test_counts_wins_losses_and_games():
    # Each pair is (team's points, opponent's points): 3 wins and 1 loss.
    record = calculate_record([(110, 100), (99, 98), (90, 95), (120, 101)])

    assert (record.wins, record.losses, record.games_played) == (3, 1, 4)
    assert record.win_percentage == 0.75


def test_no_games_has_no_win_percentage():
    record = calculate_record([])

    assert record.games_played == 0
    assert record.win_percentage is None
