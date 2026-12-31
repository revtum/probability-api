"""Keeps the v2 documentation complete and up to date."""

import json

import pytest

from app.database.connection import get_session
from app.main import app
from app.routes.v2.examples import EXAMPLES_PATH
from app.schemas.v2 import best_bets, home, lineup, matches, picks, player_stats, predictions, teams
from app.schemas.v2.common import Item, ItemList
from scripts.api_docs import DOCS_PATH, render

SPEC = app.openapi()
V2_PATHS = [
    path for path in SPEC["paths"] if path.startswith("/v2") and "get" in SPEC["paths"][path]
]


@pytest.mark.parametrize("path", V2_PATHS)
def test_every_endpoint_has_a_purpose_and_example(path):
    operation = SPEC["paths"][path]["get"]

    assert operation["summary"]
    assert operation["description"]
    assert operation["responses"]["200"]["content"]["application/json"]["example"]


@pytest.mark.parametrize(
    ("name", "model"),
    [
        ("home", Item[home.HomePage]),
        ("matches", ItemList[matches.MatchSummary]),
        ("match", Item[matches.MatchDetail]),
        ("teams", ItemList[teams.TeamOverview]),
        ("team", Item[teams.TeamProfile]),
        ("standings", Item[teams.Standings]),
        ("analytics", Item[teams.AnalyticsReport]),
        ("matchup", Item[predictions.Matchup]),
        ("model", Item[predictions.ModelInfo]),
        ("upcoming", ItemList[matches.PredictedMatch]),
        ("history", ItemList[matches.CheckedMatch]),
        ("performance", Item[predictions.Performance]),
        ("playerStats", ItemList[player_stats.UpcomingPlayerStat]),
        ("bestBets", Item[best_bets.BestBets]),
        ("lineup", Item[lineup.GameLineup]),
        ("roster", Item[lineup.DayRoster]),
        ("picks", ItemList[picks.SavedPick]),
        ("savedPick", Item[picks.SavedPick]),
        ("pickSummary", Item[picks.PickSummary]),
        ("compareOdds", ItemList[best_bets.OddsComparison]),
        ("statLine", Item[player_stats.StatLine]),
        ("statsHistory", ItemList[player_stats.CheckedPlayerStat]),
        ("statsPerformance", Item[player_stats.StatsPerformance]),
    ],
)
def test_examples_match_the_real_response_shape(name, model):
    example = json.loads(EXAMPLES_PATH.read_text(encoding="utf-8"))[name]

    assert model.model_validate(example).model_dump(mode="json", by_alias=True) == example


def test_documented_examples_keep_null_fields():
    examples = json.loads(EXAMPLES_PATH.read_text(encoding="utf-8"))
    operation = SPEC["paths"]["/v2/home"]["get"]
    shown = operation["responses"]["200"]["content"]["application/json"]["example"]

    assert shown == examples["home"]
    assert shown["data"]["upcomingMatches"][0]["home"]["score"] is None


def test_guide_is_up_to_date(monkeypatch):
    # The guide shows a real error, which needs no data. So this works without a .env file.
    monkeypatch.setitem(app.dependency_overrides, get_session, lambda: None)
    # If this fails, run: .venv\Scripts\python -m scripts.api_docs
    assert DOCS_PATH.read_text(encoding="utf-8") == render()


def test_object_names_are_readable():
    # Two classes with the same name in v1 and v2 would get names like app__schemas__v2.
    assert [name for name in SPEC["components"]["schemas"] if "__" in name] == []
