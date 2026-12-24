from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.database.connection import get_session
from app.main import app
from app.providers.base import SeasonType
from app.sync.nba import sync_season
from tests.helpers import AAA, BBB, CCC, FakeProvider, game


@pytest.fixture
def client(session):
    games = [
        game("1", AAA, BBB, 110, 100),
        game("2", BBB, AAA, 120, 90, date=date(2025, 1, 6)),
        game("3", CCC, AAA, 80, 101, date=date(2025, 1, 7)),
        game("4", AAA, CCC, 99, 98, date=date(2025, 5, 1), season_type=SeasonType.PLAYOFFS),
        game("5", AAA, BBB, None, None, date=date(2025, 1, 8), status="postponed"),
    ]
    sync_season(session, FakeProvider(games), 2024)
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def team_id(client, abbreviation):
    teams = client.get("/v1/nba/teams").json()
    return next(team["id"] for team in teams if team["abbreviation"] == abbreviation)


def test_lists_teams_by_name(client):
    teams = client.get("/v1/nba/teams").json()

    assert [team["full_name"] for team in teams] == ["Test AAA", "Test BBB", "Test CCC"]


def test_lists_games_in_date_order(client):
    body = client.get("/v1/nba/games").json()

    assert body["total"] == 5
    first = body["games"][0]
    assert first["date"] == "2025-01-05"
    assert first["home_team"]["abbreviation"] == "AAA"
    assert first["away_team"]["abbreviation"] == "BBB"
    assert (first["home_score"], first["away_score"]) == (110, 100)
    assert body["games"][-1]["season_type"] == "playoffs"


@pytest.mark.parametrize(
    ("query", "expected_total"),
    [
        ({"season": 2024}, 5),
        ({"season": 2023}, 0),
        ({"date": "2025-01-06"}, 1),
        ({"season_type": "playoffs"}, 1),
    ],
)
def test_filters_games(client, query, expected_total):
    assert client.get("/v1/nba/games", params=query).json()["total"] == expected_total


def test_team_filter_includes_home_and_away_games(client):
    params = {"team_id": team_id(client, "CCC")}

    assert client.get("/v1/nba/games", params=params).json()["total"] == 2


def test_pages_through_games(client):
    body = client.get("/v1/nba/games", params={"limit": 2, "offset": 1}).json()

    assert body["total"] == 5
    assert [item["date"] for item in body["games"]] == ["2025-01-06", "2025-01-07"]


def test_record_counts_only_finished_regular_season_games(client):
    url = f"/v1/nba/teams/{team_id(client, 'AAA')}/record"

    body = client.get(url, params={"season": 2024}).json()

    # Won 110-100, lost 90-120, won 101-80. The playoff and postponed games don't count.
    assert (body["wins"], body["losses"], body["games_played"]) == (2, 1, 3)
    assert body["win_percentage"] == 0.6667
    assert body["season_type"] == "regular"


def test_record_for_playoffs(client):
    url = f"/v1/nba/teams/{team_id(client, 'AAA')}/record"

    body = client.get(url, params={"season": 2024, "season_type": "playoffs"}).json()

    assert (body["wins"], body["losses"]) == (1, 0)


def test_record_without_games_has_no_percentage(client):
    url = f"/v1/nba/teams/{team_id(client, 'AAA')}/record"

    body = client.get(url, params={"season": 2020}).json()

    assert body["games_played"] == 0
    assert body["win_percentage"] is None


def test_unknown_team_returns_404(client):
    response = client.get("/v1/nba/teams/999999/record", params={"season": 2024})

    assert response.status_code == 404


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"date": "soon"}])
def test_bad_filters_return_422(client, params):
    assert client.get("/v1/nba/games", params=params).status_code == 422


def test_unreachable_database_returns_503():
    def broken_session():
        raise OperationalError("SELECT 1", {}, Exception("secret connection details"))

    app.dependency_overrides[get_session] = broken_session
    try:
        response = TestClient(app).get("/v1/nba/teams")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert "secret" not in response.text
