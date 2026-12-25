"""Tests for tracking picks and for win chances that react to who's out. Uses the made-up
games from test_sync_players."""

import datetime as dt

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.calculations.pick_tracker import (
    PickResult,
    accuracy_range,
    break_even_rate,
    profit_per_100,
    settle,
)
from app.database.connection import get_session
from app.database.models import Game, PlayerGame, SavedPick
from app.main import app
from app.predictions.model_file import load_report
from app.routes.dependencies import get_now, get_today
from app.sync.players import update_lineups
from tests.test_predictions_api import REPORT
from tests.test_sync_players import SETTINGS, TODAY, games, injury, load  # noqa: F401

NOW = dt.datetime.combine(TODAY, dt.time(12), dt.UTC)
LINEUP = "/v2/predictions/player-stats/lineup"


@pytest.fixture
def client(session, games):  # noqa: F811
    load(session, injury("AAA 0"), injury("BBB 0", status="questionable"))
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_today] = lambda: TODAY
    app.dependency_overrides[get_now] = lambda: NOW
    app.dependency_overrides[load_report] = lambda: REPORT.model_copy(
        update={"settings": SETTINGS}
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def match(session, client):
    return session.scalars(
        select(Game).where(Game.status == "scheduled").order_by(Game.date)
    ).first()


def lineup(client, match, **params):
    response = client.get(LINEUP, params={"matchId": match.id} | params)
    assert response.status_code == 200, response.text
    return response.json()["data"]


@pytest.fixture
def ids(client, match):
    return {
        item["player"]["name"]: item["player"]["id"] for item in lineup(client, match)["roster"]
    }


def save(client, match, **parts):
    response = client.post("/v2/picks", json={"matchId": match.id} | parts)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def player_pick(player, line, side="over", **parts):
    return {"playerId": player, "stat": "points", "line": line, "side": side} | parts


def finish(session, match, points=None, home_score=110, status="final"):
    """Play the game. points gives players' real points, and nobody else played."""
    session.execute(
        update(Game)
        .where(Game.id == match.id)
        .values(status=status, home_score=home_score, away_score=100)
    )
    example = session.scalars(select(PlayerGame)).first()
    columns = {
        column.name: getattr(example, column.name)
        for column in PlayerGame.__table__.columns
        if column.name != "id"
    }
    for player_id, value in (points or {}).items():
        changed = {"game_id": match.id, "player_id": player_id, "points": value}
        session.add(PlayerGame(**columns | changed))
    session.commit()
    session.expire_all()


# The math


def test_settling_a_line():
    assert settle("over", 24.5, 25) == PickResult.WON
    assert settle("over", 24.5, 24) == PickResult.LOST
    assert settle("under", 24.5, 24) == PickResult.WON
    assert settle("under", 24, 24) == settle("over", 24, 24) == PickResult.PUSH


def test_profit_and_break_even():
    assert profit_per_100(PickResult.WON, 150) == pytest.approx(150)
    assert profit_per_100(PickResult.WON, -200) == pytest.approx(50)
    assert profit_per_100(PickResult.LOST, -200) == -100
    assert profit_per_100(PickResult.PUSH, 150) == 0
    # 110 / 210 and 100 / 250
    assert break_even_rate(-110) == pytest.approx(0.5238, abs=0.0001)
    assert break_even_rate(150) == pytest.approx(0.4)


def test_accuracy_range_matches_a_published_example():
    # The Wilson interval for 5 of 10 is 0.2366 to 0.7634.
    assert accuracy_range(5, 10) == pytest.approx((0.2366, 0.7634), abs=0.0001)
    low, high = accuracy_range(3, 3)
    assert (0.4 < low < 0.5, high) == (True, 1)


# Win chances


def test_marking_players_changes_the_win_chance(client, match, ids):
    normal = lineup(client, match)
    without = lineup(client, match, out=ids["BBB 0"])
    healthy = lineup(client, match, playing=ids["AAA 0"])

    def home(body):
        return body["match"]["prediction"]["homeWinProbability"]

    # AAA is at home and already without its star.
    assert home(normal) == normal["homeWinProbabilityBefore"] < 0.5
    assert home(without) == pytest.approx(0.5, abs=0.001)
    assert home(healthy) == pytest.approx(0.5, abs=0.001)
    assert without["homeWinProbabilityBefore"] == home(normal)


def test_marking_what_the_report_says_changes_nothing(client, match, ids):
    normal = lineup(client, match)
    same = lineup(client, match, out=ids["AAA 0"], playing=ids["BBB 1"])

    assert same["match"]["prediction"] == normal["match"]["prediction"]


# Saving


def test_saving_a_player_pick(client, match, ids):
    pick = save(client, match, **player_pick(ids["BBB 1"], 20.5, "under", americanOdds=-115))
    line = client.get(
        "/v2/predictions/player-stats/line",
        params={
            "matchId": match.id, "playerId": ids["BBB 1"], "stat": "points", "line": 20.5,
        },
    ).json()["data"]

    assert (pick["player"]["name"], pick["team"]["abbreviation"]) == ("BBB 1", "BBB")
    assert (pick["pick"], pick["line"], pick["americanOdds"]) == ("under", 20.5, -115)
    assert pick["chance"] == line["underProbability"]
    assert (pick["result"], pick["actual"], pick["profitPer100"]) == ("pending", None, None)
    assert client.get("/v2/picks").json()["data"] == [pick]


def test_saved_chances_use_the_marked_players(client, match, ids):
    normal = save(client, match, **player_pick(ids["BBB 1"], 14.5))
    without = save(client, match, **player_pick(ids["BBB 1"], 14.5, out=[ids["BBB 0"]]))
    win = save(client, match, side="away")
    weaker = save(client, match, side="away", out=[ids["BBB 0"]])

    assert without["chance"] > normal["chance"]
    assert win["chance"] > weaker["chance"]
    # Saving the same picks again replaced them.
    assert (without["id"], weaker["id"]) == (normal["id"], win["id"])
    assert client.get("/v2/picks").json()["meta"]["totalItems"] == 2


def test_picks_are_scored_after_the_game(client, session, match, ids):
    save(client, match, side="home", americanOdds=200)
    save(client, match, side="away")
    save(client, match, **player_pick(ids["BBB 1"], 20.5, americanOdds=-110))
    save(client, match, **player_pick(ids["BBB 2"], 14))
    save(client, match, **player_pick(ids["BBB 3"], 10.5, americanOdds=-110))
    finish(session, match, {ids["BBB 1"]: 12, ids["BBB 2"]: 14})

    found = client.get("/v2/picks", params={"status": "finished"}).json()["data"]
    results = [(item["result"], item["actual"], item["profitPer100"]) for item in found]
    assert results == [
        ("void", None, 0),
        ("push", 14, None),
        ("lost", 12, -100),
        ("lost", None, None),
        ("won", None, 200),
    ]
    summary = client.get("/v2/picks/summary").json()["data"]
    assert (summary["saved"], summary["pending"]) == (5, 0)
    assert (summary["correct"], summary["wrong"], summary["accuracy"]) == (1, 2, 0.3333)
    assert (summary["picksWithOdds"], summary["accuracyWithOdds"]) == (2, 0.5)
    assert summary["profitPer100"] == 50
    # The average of 1/3 and 11/21.
    assert summary["breakEvenAccuracy"] == pytest.approx(0.4286, abs=0.0001)


def test_player_picks_wait_for_player_stats(client, session, match, ids):
    save(client, match, **player_pick(ids["BBB 1"], 20.5))
    finish(session, match)

    assert client.get("/v2/picks").json()["data"][0]["result"] == "pending"
    assert client.get("/v2/picks/summary").json()["data"]["accuracy"] is None


def test_canceled_games_are_void(client, session, match):
    save(client, match, side="home")
    finish(session, match, status="canceled")

    assert client.get("/v2/picks").json()["data"][0]["result"] == "void"


def test_updating_the_data_keeps_saved_picks(client, session, match, ids):
    pick = save(client, match, **player_pick(ids["BBB 1"], 20.5))
    load(session)
    update_lineups(session)

    assert client.get("/v2/picks").json()["data"] == [pick]


def test_deleting_a_pick(client, session, match):
    pick = save(client, match, side="home")

    assert client.delete(f"/v2/picks/{pick['id']}").status_code == 204
    assert client.delete(f"/v2/picks/{pick['id']}").status_code == 404
    assert session.scalars(select(SavedPick)).all() == []


@pytest.mark.parametrize(
    "parts",
    [
        {"side": "over"},
        {"side": "home", "line": 5.5},
        {"side": "home", "americanOdds": 50},
        {"side": "home", "typo": 1},
        {"side": "over", "playerId": 1, "stat": "points", "line": 20.3},
    ],
)
def test_impossible_picks_are_refused(client, match, parts):
    response = client.post("/v2/picks", json={"matchId": match.id} | parts)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_parameter"


def test_picks_cant_be_saved_late_or_for_players_who_are_out(client, session, match, ids):
    for player in ("AAA 0", "BBB 0"):
        body = {"matchId": match.id} | player_pick(ids[player], 20.5, out=[ids["BBB 0"]])
        assert client.post("/v2/picks", json=body).status_code == 404

    session.execute(
        update(Game).where(Game.id == match.id).values(start_time=NOW - dt.timedelta(minutes=1))
    )
    late = client.post("/v2/picks", json={"matchId": match.id, "side": "home"})
    assert late.status_code == 404


def test_other_websites_cant_save_picks(client):
    asked = {"Origin": "https://other.example", "Access-Control-Request-Method": "POST"}

    assert client.options("/v2/picks", headers=asked).status_code == 400
