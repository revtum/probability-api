from datetime import date

import pytest
from sqlalchemy import func, select

from app.database.models import Game, Team
from app.providers.base import SeasonType
from app.sync.nba import find_incomplete_teams, last_finished_seasons, sync_season
from tests.helpers import AAA, BBB, CCC, FakeProvider, game


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_saves_teams_and_games(session):
    result = sync_season(session, FakeProvider([game("10"), game("11", away=CCC)]), 2024)

    assert (result.added, result.updated) == (2, 0)
    assert count(session, Team) == 3
    saved = session.scalar(select(Game).where(Game.provider_id == "10"))
    assert saved.provider == "fake"
    assert saved.home_team.abbreviation == "AAA"
    assert saved.away_team.abbreviation == "BBB"
    assert (saved.home_score, saved.away_score) == (110, 100)
    assert saved.fetched_at is not None


def test_running_twice_updates_instead_of_duplicating(session):
    unfinished = game("10", home_score=None, away_score=None, status="scheduled")
    sync_season(session, FakeProvider([unfinished]), 2024)

    result = sync_season(session, FakeProvider([game("10")]), 2024)

    assert (result.added, result.updated) == (0, 1)
    assert count(session, Game) == 1
    assert count(session, Team) == 2
    saved = session.scalar(select(Game))
    assert saved.status == "final"
    assert saved.home_score == 110


def test_reports_skipped_games(session):
    result = sync_season(session, FakeProvider([game("10")], skipped_ids=["99"]), 2024)

    assert result.skipped_ids == ["99"]


def test_finds_teams_without_82_regular_season_games(session):
    games = [game(str(number)) for number in range(82)]
    games.append(game("cup", season_type=SeasonType.CUP))
    games.append(game("extra", home=CCC, away=AAA))
    sync_season(session, FakeProvider(games), 2024)

    # AAA played 83 regular-season games, BBB 82 and CCC 1. The cup game is ignored.
    assert find_incomplete_teams(session, 2024) == {"AAA": 83, "CCC": 1}


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (date(2026, 12, 24), [2021, 2022, 2023, 2024, 2025]),
        (date(2026, 6, 30), [2020, 2021, 2022, 2023, 2024]),
        (date(2026, 7, 1), [2021, 2022, 2023, 2024, 2025]),
    ],
)
def test_last_finished_seasons(today, expected):
    assert last_finished_seasons(today, 5) == expected
