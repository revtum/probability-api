"""Tests for the over/under endpoints, using the made-up games from test_sync_players."""

import pytest
from fastapi.testclient import TestClient

from app.calculations.player_stats import Stat
from app.database.connection import get_session
from app.database.models import StatProjection
from app.main import app
from app.presentation.player_stats import _reasons
from app.routes.dependencies import get_today
from tests.test_sync_players import TODAY, games, injury, load  # noqa: F401

URL = "/v2/predictions/player-stats"


@pytest.fixture
def client(session, games):  # noqa: F811
    load(session, injury("AAA 0"), injury("BBB 0", status="questionable"))
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_today] = lambda: TODAY
    yield TestClient(app)
    app.dependency_overrides.clear()


def get(client, path="", **params):
    """Asks about points, unless another stat is given."""
    if path != "/performance":
        params = {"stat": "points"} | params
    response = client.get(URL + path, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_upcoming_players(client):
    body = get(client, sort="-projection")
    names = [item["player"]["name"] for item in body["data"]]

    # Six players a side over two games, without the injured star.
    assert body["meta"]["totalItems"] == 22
    assert "AAA 0" not in names
    star = body["data"][0]
    assert (star["player"]["name"], star["team"]["abbreviation"]) == ("BBB 0", "BBB")
    assert star["opponent"]["abbreviation"] == "AAA"
    assert (star["isHome"], star["isQuestionable"]) == (False, True)
    assert (star["seasonAverage"], star["line"], star["seasonGames"]) == (40.0, 40.5, 12)
    assert star["recentGames"] == [40] * 10
    assert star["pick"] == ("over" if star["overProbability"] >= 0.5 else "under")
    assert star["confidence"] == max(star["overProbability"], star["underProbability"])
    assert star["likelyRange"]["low"] < star["projection"] < star["likelyRange"]["high"]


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
    response = client.get(f"{URL}/line", params={"stat": "points", "matchId": 1, "playerId": 1, "line": line})

    assert response.status_code == 422
    assert response.json()["error"]["fields"][0]["name"] == "line"


def test_unknown_player_is_not_found(client):
    response = client.get(f"{URL}/line", params={"stat": "points", "matchId": 1, "playerId": 9999, "line": 10.5})

    assert response.status_code == 404


def test_history_marks_each_pick(client):
    body = get(client, "/history")

    # Projections start after ten games, so games 11 and 12 have them.
    assert body["meta"]["totalItems"] == 24
    for item in body["data"]:
        went_over = item["actual"] > item["line"]
        assert item["wasCorrect"] == ((item["pick"] == "over") == went_over)
    counts = [get(client, "/history", result=r)["meta"]["totalItems"] for r in ("correct", "wrong")]
    assert sum(counts) == 24


def test_performance_matches_the_history(client):
    body = get(client, "/performance")["data"]
    points = body["stats"][0]
    correct = get(client, "/history", result="correct")["meta"]["totalItems"]

    assert body["availableSeasons"] == [{"year": 2025, "label": "2025-26"}]
    assert (points["stat"], points["predictionsTested"], points["correct"]) == (
        "points", 24, correct,
    )
    # Everyone always hits their average, so always choosing under is always right.
    assert (points["seasonAverageMiss"], points["simpleAccuracy"]) == (0, 1)
    assert sum(group["games"] for group in points["byConfidence"]) == 24
    assert client.get(f"{URL}/performance", params={"season": 2024}).status_code == 422


def test_every_stat_is_covered(client):
    performance = get(client, "/performance")["data"]["stats"]
    one_player = client.get(
        URL, params={"player": "BBB 0", "dateTo": TODAY.isoformat()}
    ).json()["data"]

    assert [item["stat"] for item in performance] == list(Stat)
    assert {item["stat"] for item in one_player} == set(Stat)


def test_combined_stats_use_their_own_numbers(client):
    item = get(client, stat="pointsReboundsAssists", player="BBB 0")["data"][0]

    assert item["seasonAverage"] == 40.0
    assert get(client, stat="rebounds", player="BBB 0")["data"][0]["recentGames"] == [0] * 10


def test_unknown_stats_are_refused(client):
    assert client.get(URL, params={"stat": "dunks"}).status_code == 422


def lineup(client, **params):
    match = get(client)["data"][0]["match"]["id"]
    return get_lineup(client, match, **params)


def get_lineup(client, match, **params):
    response = client.get(f"{URL}/lineup", params={"matchId": match} | params)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def projections(body, before=False):
    field = "projectionBefore" if before else "projection"
    return {
        item["player"]["name"]: item[field] for item in body["picks"] if item["stat"] == "points"
    }


def test_the_lineup_shows_the_injury_report(client):
    body = lineup(client)
    players = {item["player"]["name"]: item for item in body["roster"]}

    assert len(players) == 12
    assert (players["AAA 0"]["status"], players["AAA 0"]["missProbability"]) == ("out", 1)
    assert players["BBB 0"]["status"] == "questionable"
    assert players["BBB 1"]["status"] == "playing"
    assert "AAA 0" not in projections(body)
    assert projections(body) == projections(body, before=True)


def test_teammates_get_more_when_a_star_is_out(client):
    body = lineup(client)
    ids = {item["player"]["name"]: item["player"]["id"] for item in body["roster"]}

    without = lineup(client, out=ids["BBB 0"])
    playing = lineup(client, playing=ids["BBB 0"])

    before, after, sure = projections(body), projections(without), projections(playing)
    assert "BBB 0" not in after
    # He was 50% likely to play, so being sure either way changes his teammates only.
    assert after["BBB 1"] > before["BBB 1"] > sure["BBB 1"]
    assert after["AAA 1"] == before["AAA 1"]
    assert sure["BBB 0"] == before["BBB 0"]
    assert not any(item["isQuestionable"] for item in playing["picks"])


def test_a_line_can_use_the_same_changes(client):
    body = lineup(client)
    ids = {item["player"]["name"]: item["player"]["id"] for item in body["roster"]}
    asked = {"matchId": body["match"]["id"], "playerId": ids["BBB 1"], "line": 14.5}

    normal = get(client, "/line", **asked)["data"]
    without = get(client, "/line", **asked, out=ids["BBB 0"])["data"]

    assert without["overProbability"] > normal["overProbability"]


def test_the_day_roster_matches_each_games_lineup(client):
    def roster(date):
        response = client.get(f"{URL}/roster", params={"date": date})
        assert response.status_code == 200, response.text
        return response.json()["data"]["players"]

    one_game = lineup(client)
    players = roster(TODAY.isoformat())

    assert {item.pop("matchId") for item in players} == {one_game["match"]["id"]}
    assert {item["player"]["name"]: item for item in players} == {
        item["player"]["name"]: item for item in one_game["roster"]
    }
    assert roster("2030-01-01") == []
    assert client.get(f"{URL}/roster").status_code == 422


def test_only_upcoming_matches_have_a_lineup(client):
    assert client.get(f"{URL}/lineup", params={"matchId": 1}).status_code == 404
    wrong = client.get(f"{URL}/lineup", params={"matchId": 1, "out": "1,x"})
    assert wrong.status_code == 422


def test_reasons_lead_from_the_average_to_the_projection():
    row = StatProjection(
        season_average=20.0, projection=22.0, opponent_effect=0.05, home_effect=0.01,
        rest_effect=-0.03, teammates_effect=0.0,
    )
    reasons = {reason.factor: reason.effect for reason in _reasons(row)}

    # ln(22 / 20) is 0.0953, so 0.0653 is left for form. Under 2% isn't shown.
    assert reasons == {"form": 0.067, "opponent": 0.051, "rest": -0.03}
    assert list(reasons) == ["form", "opponent", "rest"]


def test_small_averages_and_old_rows_have_no_reasons():
    effects = {"home_effect": 0.0, "rest_effect": 0.0, "teammates_effect": 0.0}
    small = StatProjection(season_average=0.4, projection=0.8, opponent_effect=0.3, **effects)
    old = StatProjection(season_average=20.0, projection=22.0)

    assert _reasons(small) == _reasons(old) == []


def test_a_missing_star_shows_up_in_the_reasons(client):
    body = lineup(client)
    ids = {item["player"]["name"]: item["player"]["id"] for item in body["roster"]}

    def teammates(body):
        [pick] = [
            item for item in body["picks"]
            if item["stat"] == "points" and item["player"]["name"] == "BBB 1"
        ]
        return {item["factor"]: item["effect"] for item in pick["reasons"]}.get("teammates", 0)

    assert teammates(lineup(client, out=ids["BBB 0"])) > teammates(body)
    assert get(client)["data"][0]["recentMinutes"] > 0
