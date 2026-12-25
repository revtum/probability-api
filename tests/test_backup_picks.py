"""Tests for backing up saved picks. All games and players are made up."""

import datetime as dt
import json

import pytest
from sqlalchemy import delete, func, select

from app.database.models import Game, Player, SavedPick
from scripts.backup_picks import back_up, restore
from tests.test_sync_players import games, load  # noqa: F401

DAY = dt.date(2025, 12, 1)
SAVED_AT = dt.datetime(2025, 12, 1, 12, tzinfo=dt.UTC)


@pytest.fixture
def picks(session, games):  # noqa: F811
    load(session)
    game, player = session.scalars(select(Game)).first(), session.scalars(select(Player)).first()
    common = {"game_id": game.id, "team_id": game.home_team_id, "saved_at": SAVED_AT}
    session.add(SavedPick(**common, side="win", chance=0.6))
    session.add(
        SavedPick(
            **common, side="over", chance=0.7, player_id=player.id, stat="points", line=20.5,
            american_odds=-110,
        )
    )
    session.commit()


def saved(session):
    names = ("game_id", "team_id", "player_id", "stat", "line", "side", "american_odds", "chance")
    rows = session.scalars(select(SavedPick).order_by(SavedPick.side))
    return [tuple(getattr(row, name) for name in names) for row in rows]


def test_picks_come_back_after_being_lost(session, picks, tmp_path):
    before = saved(session)
    assert back_up(session, tmp_path, DAY) == 2
    session.execute(delete(SavedPick))
    session.commit()

    assert restore(session, tmp_path) == (2, 0)
    assert saved(session) == before


def test_restoring_never_changes_picks_that_are_still_there(session, picks, tmp_path):
    back_up(session, tmp_path, DAY)
    session.scalars(select(SavedPick).where(SavedPick.side == "over")).one().american_odds = 150
    session.commit()

    assert restore(session, tmp_path) == (0, 0)
    assert [row[6] for row in saved(session)] == [150, None]


def test_an_empty_database_never_replaces_a_backup(session, picks, tmp_path):
    back_up(session, tmp_path, DAY)
    session.execute(delete(SavedPick))
    session.commit()

    assert back_up(session, tmp_path, DAY) == 0
    [path] = tmp_path.iterdir()
    assert len(json.loads(path.read_text(encoding="utf-8"))) == 2


def test_picks_without_their_game_are_counted(session, picks, tmp_path):
    back_up(session, tmp_path, DAY)
    path = tmp_path / f"picks-{DAY}.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    rows[0]["game"][1] = "not loaded"
    path.write_text(json.dumps(rows), encoding="utf-8")
    session.execute(delete(SavedPick))
    session.commit()

    assert restore(session, tmp_path) == (1, 1)
    assert session.scalar(select(func.count(SavedPick.id))) == 1


def test_nothing_to_restore(session, tmp_path):
    assert restore(session, tmp_path) == (0, 0)
