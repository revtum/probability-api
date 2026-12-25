"""Tests for loading player stats. All players and games are made up."""

import datetime as dt

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.calculations.elo import EloSettings
from app.database.connection import get_session
from app.database.models import Game, InjuryReport, Player, PlayerGame
from app.main import app
from app.predictions.model_file import load_report
from app.predictions.service import build_current_model
from app.providers.base import InjuryData, PlayerGameData, ProviderError
from app.providers.sportsdataverse import STATS, SportsDataverseClient
from app.routes.dependencies import get_today
from app.sync.nba import sync_season
from app.sync.players import sync_players, update_lineups
from tests.helpers import AAA, BBB, FakeProvider, game
from tests.test_predictions_api import REPORT

START = dt.date(2025, 11, 1)
TODAY = START + dt.timedelta(days=24)
SETTINGS = EloSettings(
    k=0, home_advantage=0, carryover=1, use_margin=False,
    lineup_weight=300, lineup_learning_weight=200,
)


def day(number):
    return START + dt.timedelta(days=number * 2)


def stat_line(date, team, name, points, score):
    stats = dict.fromkeys(STATS, 0) | {
        "points": points,
        "field_goals_made": points // 2,
        "field_goals_attempted": points,
        "minutes": 40,
        "plus_minus": 0,
    }
    return PlayerGameData(date, team, f"id-{name}", name, score, stats)


class FakePlayers:
    name = "fake"

    def __init__(self, injuries=(), wrong_score=False):
        self.injuries = list(injuries)
        self.wrong_score = wrong_score

    def fetch_player_games(self, season):
        lines = []
        for number in range(12):
            for team, score in (("AAA", 110), ("BBB", 100)):
                shown = score + 1 if self.wrong_score else score
                for place in range(6):
                    points = 40 if place == 0 else 14
                    lines.append(stat_line(day(number), team, f"{team} {place}", points, shown))
        return lines

    def fetch_injuries(self, season):
        return self.injuries


def injury(name, status="out", back=None):
    return InjuryData(TODAY, f"id-{name}", name, status, "Ankle", back)


@pytest.fixture
def games(session):
    finished = [game(str(n), AAA, BBB, 110, 100, date=day(n), season=2025) for n in range(12)]
    scheduled = [
        game(str(n), AAA, BBB, None, None, date=day(n), status="scheduled", season=2025)
        for n in (12, 14)
    ]
    sync_season(session, FakeProvider(finished + scheduled), 2025)


def load(session, *injuries):
    result = sync_players(session, FakePlayers(injuries), 2025)
    update_lineups(session)
    return result


def chances(session):
    """Chance of AAA winning each scheduled game."""
    current = build_current_model(session, SETTINGS)
    scheduled = session.scalars(select(Game).where(Game.status == "scheduled").order_by(Game.date))
    return [
        current.model.home_win_probability(
            item.home_team_id, item.away_team_id, lineup_edge=current.lineup_edges[item.id]
        )
        for item in scheduled
    ]


def test_loading_twice_does_not_duplicate(session, games):
    first = load(session, injury("AAA 0"))
    second = load(session, injury("AAA 0"))

    assert first == second
    assert (first.player_games, first.games_without_stats, first.injuries) == (144, 0, 1)
    assert len(session.scalars(select(PlayerGame)).all()) == 144
    assert len(session.scalars(select(Player)).all()) == 12
    assert len(session.scalars(select(InjuryReport)).all()) == 1


def test_stats_with_a_different_score_are_not_used(session, games):
    result = sync_players(session, FakePlayers(wrong_score=True), 2025)

    assert (result.player_games, result.games_without_stats) == (0, 12)


def test_a_star_being_out_lowers_the_chance(session, games):
    load(session)
    healthy = chances(session)
    load(session, injury("AAA 0"))
    without_star = chances(session)
    load(session, injury("AAA 5"))
    without_helper = chances(session)

    assert healthy == pytest.approx([0.5, 0.5])
    assert without_star[0] < without_helper[0] - 0.02


def test_a_player_expected_back_counts_for_the_later_game(session, games):
    load(session, injury("AAA 0", back=day(13)))

    soon, later = chances(session)

    assert soon < 0.5
    assert later == pytest.approx(0.5)


def test_questionable_players_are_expected_to_play(session, games):
    load(session, injury("AAA 0", status="questionable"))

    assert chances(session) == pytest.approx([0.5, 0.5])


def test_absences_are_shown_with_upcoming_matches(session, games):
    load(session, injury("AAA 0", back=day(13)), injury("BBB 3", status="questionable"))
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[load_report] = lambda: REPORT.model_copy(
        update={"settings": SETTINGS}
    )
    app.dependency_overrides[get_today] = lambda: TODAY
    try:
        client = TestClient(app)
        soon, later = client.get("/v2/predictions/upcoming").json()["data"]
        detail = client.get(f"/v2/matches/{soon['id']}").json()["data"]
    finally:
        app.dependency_overrides.clear()

    assert soon["absences"] == detail["absences"]
    assert soon["absences"]["home"] == [
        {
            "playerName": "AAA 0",
            "status": "out",
            "reason": "Ankle",
            "usualMinutes": 40.0,
            "reportDate": TODAY.isoformat(),
        }
    ]
    assert [item["status"] for item in soon["absences"]["away"]] == ["questionable"]
    assert later["absences"]["home"] == []


def test_predictions_work_without_player_data(session, games):
    update_lineups(session)

    assert chances(session) == [0.5, 0.5]


@pytest.mark.parametrize("status", [404, 500])
def test_provider_problems_are_reported(status):
    client = SportsDataverseClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(status))
    )

    with pytest.raises(ProviderError):
        client.fetch_player_games(2025)


def test_a_web_page_instead_of_a_file_is_reported():
    client = SportsDataverseClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text="<html>"))
    )

    with pytest.raises(ProviderError, match="unexpected file"):
        client.fetch_player_games(2025)


def test_seasons_without_injury_reports_are_empty():
    client = SportsDataverseClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(404))
    )

    assert client.fetch_injuries(2023) == []
