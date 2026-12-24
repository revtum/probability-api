"""Tests for the over/under endpoints, using the made-up games from test_sync_players."""

import pytest
from fastapi.testclient import TestClient

from app.database.connection import get_session
from app.main import app
from app.routes.dependencies import get_today
from tests.test_sync_players import TODAY, games, injury, load  # noqa: F401

URL = "/v2/predictions/player-points"


@pytest.fixture
def client(session, games):  # noqa: F811
    load(session, injury("AAA 0"), injury("BBB 0", status="questionable"))
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_today] = lambda: TODAY
    yield TestClient(app)
    app.dependency_overrides.clear()


def get(client, path="", **params):
    response = client.get(URL + path, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_upcoming_players(client):
    body = get(client, sort="-projectedPoints")
    names = [item["player"]["name"] for item in body["data"]]

    # Six players a side over two games, without the injured star.
    assert body["meta"]["totalItems"] == 22
    assert "AAA 0" not in names
    star = body["data"][0]
    assert (star["player"]["name"], star["team"]["abbreviation"]) == ("BBB 0", "BBB")
    assert star["opponent"]["abbreviation"] == "AAA"
    assert (star["isHome"], star["isQuestionable"]) == (False, True)
    assert (star["seasonAverage"], star["line"], star["seasonGames"]) == (40.0, 40.5, 12)
    assert star["recentPoints"] == [40] * 5
    assert star["pick"] == ("over" if star["overProbability"] >= 0.5 else "under")
    assert star["confidence"] == max(star["overProbability"], star["underProbability"])
    assert star["likelyRange"]["low"] < star["projectedPoints"] < star["likelyRange"]["high"]


def test_filters_and_order(client):
    strongest = [item["confidence"] for item in get(client, sort="-confidence")["data"]]
    one_day = get(client, dateTo=TODAY.isoformat())
    found = get(client, player="bbb 3")["data"]

    assert strongest == sorted(strongest, reverse=True)
    assert one_day["meta"]["totalItems"] == 11
    assert {item["player"]["name"] for item in found} == {"BBB 3"}
    # Special characters are ordinary text in a search.
    assert get(client, player="%")["data"] == []


def test_a_line_from_a_sportsbook(client):
    item = get(client, player="BBB 0")["data"][0]
    ids = {"matchId": item["match"]["id"], "playerId": item["player"]["id"]}

    low = get(client, "/line", **ids, line=20.5)["data"]
    high = get(client, "/line", **ids, line=60)["data"]

    assert low["pick"] == "over"
    assert high["pick"] == "under"
    assert low["tieProbability"] == 0
    assert high["tieProbability"] > 0
    same = get(client, "/line", **ids, line=item["line"])["data"]
    assert same["overProbability"] == item["overProbability"]


@pytest.mark.parametrize("line", [0, 20.3, 101, "abc"])
def test_impossible_lines_are_refused(client, line):
    response = client.get(f"{URL}/line", params={"matchId": 1, "playerId": 1, "line": line})

    assert response.status_code == 422
    assert response.json()["error"]["fields"][0]["name"] == "line"


def test_unknown_player_is_not_found(client):
    response = client.get(f"{URL}/line", params={"matchId": 1, "playerId": 9999, "line": 10.5})

    assert response.status_code == 404


def test_history_marks_each_pick(client):
    body = get(client, "/history")

    # Projections start after ten games, so games 11 and 12 have them.
    assert body["meta"]["totalItems"] == 24
    for item in body["data"]:
        went_over = item["actualPoints"] > item["line"]
        assert item["wasCorrect"] == ((item["pick"] == "over") == went_over)
    counts = [get(client, "/history", result=r)["meta"]["totalItems"] for r in ("correct", "wrong")]
    assert sum(counts) == 24


def test_performance_matches_the_history(client):
    body = get(client, "/performance")["data"]
    correct = get(client, "/history", result="correct")["meta"]["totalItems"]

    assert (body["predictionsTested"], body["correct"]) == (24, correct)
    assert body["availableSeasons"] == [{"year": 2025, "label": "2025-26"}]
    assert body["seasonAverageMiss"] == 0
    assert sum(group["games"] for group in body["byConfidence"]) == 24
    assert client.get(f"{URL}/performance", params={"season": 2024}).status_code == 422
