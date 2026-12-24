import pytest

from app.calculations.evaluation import calibration, score_predictions

# (chance given to the home team, did the home team win?)
PREDICTIONS = [(0.8, True), (0.6, False)]


def test_scores_worked_out_by_hand():
    scores = score_predictions(PREDICTIONS)

    assert scores.games == 2
    assert scores.accuracy == 0.5
    # (0.2 ** 2 + 0.6 ** 2) / 2
    assert scores.brier_score == pytest.approx(0.2)
    # (-ln(0.8) - ln(0.4)) / 2
    assert scores.log_loss == pytest.approx(0.569717, abs=1e-6)


def test_always_saying_fifty_percent():
    scores = score_predictions([(0.5, True), (0.5, False)])

    assert scores.brier_score == 0.25
    assert scores.log_loss == pytest.approx(0.693147, abs=1e-6)


def test_no_predictions_is_an_error():
    with pytest.raises(ValueError):
        score_predictions([])


def test_calibration_groups_predictions_and_skips_empty_groups():
    groups = calibration([(0.61, True), (0.69, False), (0.72, True), (1.0, True)])

    assert [(group.low, group.high, group.games) for group in groups] == [
        (0.6, 0.7, 2),
        (0.7, 0.8, 1),
        (0.9, 1.0, 1),
    ]
    assert groups[0].average_predicted == pytest.approx(0.65)
    assert groups[0].actual == 0.5
