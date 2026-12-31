"""Tests for remembering the rating model between requests. All data is made up."""

from dataclasses import replace
from datetime import date

import pytest
from sqlalchemy import select

from app.calculations.elo import EloSettings
from app.database.models import Absence, Game, Lineup, Player
from app.predictions import service
from app.predictions.service import NoGamesError, build_current_model, get_current_model
from app.sync.nba import sync_season
from tests.helpers import AAA, BBB, FakeProvider, game

SETTINGS = EloSettings(
    k=20, home_advantage=50, carryover=0.5, use_margin=False, lineup_weight=10
)
FIRST = game("a", AAA, BBB, 110, 100, date=date(2025, 1, 5))
SECOND = game("b", AAA, BBB, 90, 100, date=date(2025, 1, 6))
NEXT = game("c", AAA, BBB, None, None, date=date(2025, 1, 8), status="scheduled")


@pytest.fixture
def builds(session, monkeypatch):
    """Load two games, and count how often the model is built from scratch."""
    sync_season(session, FakeProvider([FIRST, NEXT]), 2024)
    calls = []

    def counted(*args):
        calls.append(args)
        return build_current_model(*args)

    monkeypatch.setattr(service, "build_current_model", counted)
    return calls


def test_model_is_built_once_while_nothing_changes(session, builds):
    first = get_current_model(session, SETTINGS)
    second = get_current_model(session, SETTINGS)

    assert len(builds) == 1
    assert second == replace(first, model=second.model)
    assert second.model.ratings == first.model.ratings


def test_new_result_rebuilds_the_model(session, builds):
    before = get_current_model(session, SETTINGS)
    sync_season(session, FakeProvider([FIRST, SECOND, NEXT]), 2024)
    after = get_current_model(session, SETTINGS)

    assert (before.games_used, after.games_used) == (1, 2)
    assert after.model.ratings == build_current_model(session, SETTINGS).model.ratings


def test_corrected_score_rebuilds_the_model(session, builds):
    before = get_current_model(session, SETTINGS)
    corrected = game("a", AAA, BBB, 100, 110, date=date(2025, 1, 5))
    sync_season(session, FakeProvider([corrected, NEXT]), 2024)
    after = get_current_model(session, SETTINGS)

    home = session.scalar(select(Game.home_team_id))
    assert before.model.rating(home) > 1500 > after.model.rating(home)


def test_new_lineups_rebuild_the_model(session, builds):
    get_current_model(session, SETTINGS)
    scheduled = session.scalar(select(Game).where(Game.status == "scheduled"))
    for team_id, change in ((scheduled.home_team_id, -2.0), (scheduled.away_team_id, 1.0)):
        session.add(Lineup(game_id=scheduled.id, team_id=team_id, change_before=change))
    session.commit()

    assert get_current_model(session, SETTINGS).lineup_edges[scheduled.id] == -3


def test_other_settings_rebuild_the_model(session, builds):
    get_current_model(session, SETTINGS)
    get_current_model(session, replace(SETTINGS, k=30))

    assert len(builds) == 2


def test_one_request_cannot_change_another_ones_ratings(session, builds):
    first = get_current_model(session, SETTINGS)
    expected = dict(first.model.ratings)
    # Predicting a game in a later season pulls the ratings toward average.
    first.model.begin_season(2025)

    assert first.model.ratings != expected
    assert get_current_model(session, SETTINGS).model.ratings == expected


def test_injuries_still_work_after_the_first_request_ends(session, builds):
    scheduled = session.scalar(select(Game).where(Game.status == "scheduled"))
    player = Player(provider="fake", provider_id="1", name="Test Player")
    session.add(player)
    session.flush()
    session.add(
        Absence(
            game_id=scheduled.id,
            team_id=scheduled.home_team_id,
            player_id=player.id,
            status="out",
            usual_minutes=30.0,
            report_date=date(2025, 1, 7),
        )
    )
    session.commit()
    game_id = scheduled.id
    get_current_model(session, SETTINGS)
    # Saving a pick commits, which makes the session forget the rows it has read.
    session.commit()
    session.close()

    [(absence, name)] = get_current_model(session, SETTINGS).absences[game_id]
    assert (absence.status, absence.usual_minutes, name) == ("out", 30.0, "Test Player")
    assert len(builds) == 1


def test_no_games_is_not_remembered(session):
    with pytest.raises(NoGamesError):
        get_current_model(session, SETTINGS)
    sync_season(session, FakeProvider([FIRST]), 2024)

    assert get_current_model(session, SETTINGS).games_used == 1
