"""Tests for choosing the day's best bets. All players are made up."""

import datetime as dt

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.calculations.best_bets import PICKS_PER_DAY, Candidate, rank_best_bets
from app.calculations.elo import EloSettings
from app.database.connection import get_session
from app.database.models import StatProjection
from app.main import app
from app.predictions.model_file import load_report
from app.routes.dependencies import get_now, get_today
from tests.test_predictions_api import REPORT
from tests.test_sync_players import TODAY, games, load  # noqa: F401

DAY = dt.date(2025, 12, 1)
NOW = dt.datetime.combine(TODAY, dt.time(6), dt.UTC)


def candidate(player, over=0.75, stat="points", average=20.0, **changes):
    values = {
        "date": DAY, "player_id": player, "stat": stat, "season_average": average,
        "line": int(average) + 0.5, "over_probability": over, "season_games": 20,
        "points_average": 20.0,
    }
    return Candidate(**values | changes)


def ranks(*candidates):
    return rank_best_bets(candidates)


def test_the_most_surprising_pick_comes_first():
    # Under 0.5 blocks is very likely, but the average alone already says so.
    obvious = candidate(1, over=0.08, stat="blocks", average=0.1)
    useful = candidate(2, over=0.75)

    assert ranks(obvious, useful) == {1: 1, 0: 2}


def test_only_one_pick_per_player_each_day():
    weaker, stronger = candidate(1, over=0.72), candidate(1, over=0.75, stat="rebounds")
    next_day = candidate(1, over=0.72, date=DAY + dt.timedelta(days=1))

    assert ranks(weaker, stronger, next_day) == {1: 1, 2: 1}


@pytest.mark.parametrize(
    "changes", [{"over": 0.69}, {"season_games": 9}, {"points_average": 9.9}]
)
def test_weak_or_uncertain_picks_are_left_out(changes):
    assert ranks(candidate(1, **changes)) == {}


def test_unders_count_too():
    assert ranks(candidate(1, over=0.25)) == {0: 1}


def test_each_day_has_a_limit():
    assert len(ranks(*(candidate(n) for n in range(30)))) == PICKS_PER_DAY


@pytest.fixture
def client(session, games):  # noqa: F811
    load(session)
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_today] = lambda: TODAY
    app.dependency_overrides[get_now] = lambda: NOW
    # Only home advantage counts, so the home team is always the pick.
    settings = EloSettings(k=0, home_advantage=100, carryover=1, use_margin=False)
    app.dependency_overrides[load_report] = lambda: REPORT.model_copy(
        update={"settings": settings}
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_best_bets_for_the_next_day_with_games(client, session):
    # Choose picks by hand: one upcoming, and two past ones of which one was right.
    rows = session.scalars(select(StatProjection).where(StatProjection.stat == "points")).all()
    past = [row for row in rows if row.actual is not None][:2]
    soon = min((row for row in rows if row.actual is None), key=lambda row: row.game_id)
    session.execute(update(StatProjection).values(best_bet_rank=None))
    for row in (*past, soon):
        row.best_bet_rank, row.over_probability = 1, 0.7
    past[0].actual, past[1].actual = 99, 0
    session.commit()

    response = client.get("/v2/predictions/best-bets")
    body = response.json()["data"]

    assert response.status_code == 200, response.text
    assert body["gameDate"] == TODAY.isoformat()
    assert len(body["availableDates"]) == 2
    [player] = body["players"]
    assert (player["player"]["id"], player["pick"]) == (soon.player_id, "over")
    assert 0 < player["averageAloneProbability"] < 0.5
    assert body["playerRecord"] == {
        "picks": 2, "correct": 1, "accuracy": 0.5, "averageConfidence": 0.7,
    }
    # 100 rating points of home advantage are worth about 64%.
    assert [match["prediction"]["pick"] for match in body["winners"]] == ["home"]


def test_a_chosen_day_and_an_empty_day(client):
    later = (TODAY + dt.timedelta(days=4)).isoformat()
    chosen = client.get("/v2/predictions/best-bets", params={"date": later}).json()["data"]
    empty = client.get("/v2/predictions/best-bets", params={"date": "2030-01-01"}).json()

    assert (chosen["gameDate"], len(chosen["winners"])) == (later, 1)
    assert (empty["data"]["players"], empty["data"]["winners"]) == ([], [])
