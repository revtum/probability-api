"""Tests for checking predictions against results. All data is made up."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.calculations.evaluation import confidence_groups
from app.database.connection import get_session
from app.main import app
from app.predictions.model_file import load_report
from app.routes.dependencies import get_today
from app.sync.nba import sync_season
from tests.helpers import AAA, BBB, CCC, FakeProvider, game
from tests.test_predictions_api import REPORT

START = date(2025, 11, 1)

# 2024 was used for tuning, so it must never appear. In 2025 AAA beats BBB three times
# and then loses, so the last prediction is wrong.
GAMES = [
    game("old", AAA, BBB, 110, 100, date=date(2025, 1, 5), season=2024),
    game("a", AAA, BBB, 110, 100, date=START, season=2025),
    game("b", BBB, AAA, 100, 110, date=START + timedelta(1), season=2025),
    game("c", AAA, BBB, 110, 100, date=START + timedelta(2), season=2025),
    game("d", AAA, BBB, 90, 100, date=START + timedelta(3), season=2025),
    game("e", CCC, BBB, None, None, date=START + timedelta(5), status="scheduled", season=2025),
    game("f", BBB, AAA, None, None, date=START + timedelta(6), status="scheduled", season=2025),
]


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[load_report] = lambda: REPORT
    app.dependency_overrides[get_today] = lambda: START + timedelta(4)
    sync_season(session, FakeProvider(GAMES), 2025)
    yield TestClient(app)
    app.dependency_overrides.clear()


def get(client, url, **params):
    response = client.get(url, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_confidence_groups_worked_out_by_hand():
    # A 30% home chance means picking the away team with 70% confidence.
    groups = confidence_groups([(0.55, True), (0.58, False), (0.3, False), (1.0, True)])

    assert [(g.low, g.high, g.games, g.correct) for g in groups] == [
        (0.5, 0.6, 2, 1),
        (0.7, 0.8, 1, 1),
        (0.9, 1.0, 1, 1),
    ]
    assert groups[0].average_confidence == pytest.approx(0.565)


def test_history_marks_each_prediction(client):
    body = get(client, "/v2/predictions/history")

    # Newest first, and without the tuning season.
    assert [item["gameDate"] for item in body["data"]] == [
        "2025-11-04", "2025-11-03", "2025-11-02", "2025-11-01",
    ]
    assert [item["prediction"]["wasCorrect"] for item in body["data"]] == [
        False, True, True, True,
    ]
    assert body["data"][0]["prediction"]["pick"] == "home"
    assert body["data"][2]["prediction"]["pick"] == "away"
    assert body["meta"]["totalItems"] == 4


def test_history_uses_the_probability_from_before_the_game(client):
    first = get(client, "/v2/predictions/history", sort="startsAt")["data"][0]

    # Before this game AAA was 1510 and BBB 1490. Half the gap carries over the summer:
    # 1505 against 1495, so 1 / (1 + 10 ** -0.025).
    assert first["prediction"]["homeWinProbability"] == 0.5144
    assert first["prediction"]["confidence"] == 0.5144


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"result": "correct"}, 3),
        ({"result": "wrong"}, 1),
        ({"minConfidence": 0.9}, 0),
        ({"season": 2025}, 4),
        ({"pageSize": 1}, 4),
    ],
)
def test_history_filters(client, params, expected):
    assert get(client, "/v2/predictions/history", **params)["meta"]["totalItems"] == expected


def test_history_by_team(client):
    teams = {t["abbreviation"]: t["id"] for t in get(client, "/v2/teams")["data"]}

    assert get(client, "/v2/predictions/history", teamId=teams["CCC"])["data"] == []


def test_most_confident_first(client):
    items = get(client, "/v2/predictions/history", sort="-confidence")["data"]
    values = [item["prediction"]["confidence"] for item in items]

    assert values == sorted(values, reverse=True)


def test_performance(client):
    body = get(client, "/v2/predictions/performance")["data"]

    assert (body["gamesTested"], body["correct"], body["accuracy"]) == (4, 3, 0.75)
    # The home team won the first and third games.
    assert body["homeTeamAccuracy"] == 0.5
    assert body["availableSeasons"] == [{"year": 2025, "label": "2025-26"}]
    [group] = body["byConfidence"]
    assert (group["confidenceFrom"], group["confidenceTo"]) == (0.5, 0.6)
    assert (group["games"], group["correct"], group["accuracy"]) == (4, 3, 0.75)


def test_performance_without_matching_games(client):
    teams = {t["abbreviation"]: t["id"] for t in get(client, "/v2/teams")["data"]}

    body = get(client, "/v2/predictions/performance", teamId=teams["CCC"])["data"]

    assert body["gamesTested"] == 0
    assert body["accuracy"] is None
    assert body["byConfidence"] == []


@pytest.mark.parametrize("url", ["/v2/predictions/history", "/v2/predictions/performance"])
def test_tuning_seasons_are_refused(client, url):
    response = client.get(url, params={"season": 2024})

    assert response.status_code == 422
    assert response.json()["error"]["fields"][0]["name"] == "season"
    assert "2025-26" in response.json()["error"]["message"]


def test_upcoming_predictions(client):
    body = get(client, "/v2/predictions/upcoming")

    assert [item["gameDate"] for item in body["data"]] == ["2025-11-06", "2025-11-07"]
    assert body["meta"]["totalItems"] == 2
    # AAA has the better rating and plays away.
    assert body["data"][1]["prediction"]["pick"] == "away"
    assert body["data"][1]["prediction"]["confidence"] > 0.5


def test_upcoming_strongest_first_and_date_filter(client):
    items = get(client, "/v2/predictions/upcoming", sort="-confidence")["data"]
    values = [item["prediction"]["confidence"] for item in items]

    assert values == sorted(values, reverse=True)
    one_day = get(client, "/v2/predictions/upcoming", dateTo="2025-11-06")
    assert one_day["meta"]["totalItems"] == 1
