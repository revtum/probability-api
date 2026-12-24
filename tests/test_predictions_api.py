"""Prediction endpoint tests, using made-up games and simple settings."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.calculations.elo import EloSettings
from app.database.connection import get_session
from app.main import app
from app.predictions.model_file import ModelReport, ScoreReport, SeasonEvaluation, load_report
from app.sync.nba import sync_season
from tests.helpers import AAA, BBB, CCC, FakeProvider, game

SCORES = ScoreReport(games=1300, accuracy=0.6, log_loss=0.65, brier_score=0.23)
REPORT = ModelReport(
    method="Elo ratings",
    settings=EloSettings(k=20, home_advantage=0, carryover=0.5, use_margin=False),
    warm_up_season=2021,
    tuning_seasons=[2022, 2023, 2024],
    baseline_home_chance=0.55,
    evaluations=[SeasonEvaluation(season=2025, model=SCORES, baseline=SCORES, calibration=[])],
)


@pytest.fixture
def empty_client(session):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[load_report] = lambda: REPORT
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def client(empty_client, session):
    games = [
        game("1", AAA, BBB, 110, 100),
        game("2", CCC, AAA, None, None, date=date(2025, 1, 9), status="scheduled"),
        game("3", BBB, CCC, None, None, date=date(2025, 1, 20), status="scheduled"),
        game("4", AAA, BBB, None, None, date=date(2025, 1, 10), status="postponed"),
        game("5", AAA, BBB, None, None, date=date(2025, 10, 21), status="scheduled", season=2025),
    ]
    sync_season(session, FakeProvider(games), 2024)
    return empty_client


def ids(client):
    return {team["abbreviation"]: team["id"] for team in client.get("/v1/nba/teams").json()}


def test_predicts_any_matchup(client):
    team = ids(client)
    params = {"home_team_id": team["AAA"], "away_team_id": team["BBB"]}

    body = client.get("/v1/nba/predictions", params=params).json()

    # AAA beat BBB once, so ratings are 1510 and 1490: 1 / (1 + 10 ** -0.05)
    assert body["home"]["win_probability"] == 0.5288
    assert body["away"]["win_probability"] == 0.4712
    assert body["home"]["rating"] == 1510.0
    assert body["home"]["fair_decimal_odds"] == 1.891
    assert body["home"]["fair_american_odds"] == -112
    assert body["away"]["fair_american_odds"] == 112
    assert body["home"]["games_used"] == 1
    assert body["basis"]["data_through"] == "2025-01-05"
    assert body["basis"]["games_used"] == 1
    assert body["basis"]["track_record"] == [
        {"season": 2025, "games": 1300, "accuracy": 0.6, "baseline_accuracy": 0.6}
    ]
    assert "estimate" in body["basis"]["note"].lower()


def test_upcoming_lists_only_scheduled_games_from_the_start_date(client):
    params = {"start_date": "2025-01-09"}

    body = client.get("/v1/nba/predictions/upcoming", params=params).json()

    listed = [
        (item["date"], item["home"]["team"]["abbreviation"], item["away"]["team"]["abbreviation"])
        for item in body["predictions"]
    ]
    assert listed == [
        ("2025-01-09", "CCC", "AAA"),
        ("2025-01-20", "BBB", "CCC"),
        ("2025-10-21", "AAA", "BBB"),
    ]
    # CCC hasn't played: 1500 against 1510.
    assert body["predictions"][0]["home"]["win_probability"] == 0.4856
    # In a new season, half of each gap from average is kept: 1505 against 1495.
    assert body["predictions"][2]["home"]["rating"] == 1505.0


def test_upcoming_limit(client):
    params = {"start_date": "2025-01-09", "limit": 1}

    body = client.get("/v1/nba/predictions/upcoming", params=params).json()

    assert len(body["predictions"]) == 1


def test_same_team_twice_returns_422(client):
    team = ids(client)["AAA"]
    params = {"home_team_id": team, "away_team_id": team}

    assert client.get("/v1/nba/predictions", params=params).status_code == 422


def test_unknown_team_returns_404(client):
    params = {"home_team_id": ids(client)["AAA"], "away_team_id": 999999}

    assert client.get("/v1/nba/predictions", params=params).status_code == 404


def test_no_loaded_games_returns_503(empty_client):
    response = empty_client.get("/v1/nba/predictions/upcoming")

    assert response.status_code == 503
    assert "No finished games" in response.json()["detail"]


def test_model_report_is_available(empty_client):
    body = empty_client.get("/v1/nba/predictions/model").json()

    assert body["settings"]["k"] == 20
    assert body["evaluations"][0]["model"]["games"] == 1300
