"""Tests for sportsbook odds. All odds, players and games are made up."""

import datetime as dt

import httpx
import pytest
from sqlalchemy import select, update

from app.calculations.best_bets import MarketChance, Quote, bet_value, market_chances, verdict
from app.calculations.player_stats import Stat
from app.database.models import BettingOdds, Game, StatProjection
from app.providers.base import ProviderError
from app.providers.the_odds_api import MARKETS, TheOddsApiClient
from app.sync.odds import choose_stats, daily_share, plain_name, sync_odds
from tests.test_best_bets import NOW, client  # noqa: F401
from tests.test_sync_players import TODAY, games, injury, load  # noqa: F401

UPDATED = "2025-11-25T05:00:00Z"
START = dt.datetime.combine(TODAY, dt.time(23), dt.UTC)


def test_value_of_a_bet():
    # Winning 60% at +100 makes 60 and loses 40 for every 100 bet.
    assert bet_value(0.6, 0, 100) == pytest.approx(20)
    # At -150, winning 60% only breaks even.
    assert bet_value(0.6, 0, -150) == pytest.approx(0)
    # A tie returns the money: win 50% at +100, lose 40%.
    assert bet_value(0.5, 0.1, 100) == pytest.approx(10)


def test_the_sportsbooks_own_chance_leaves_out_their_margin():
    quotes = [Quote("A", "over", -110), Quote("A", "under", -110), Quote("B", "over", 300)]

    # B is ignored, because its margin is unknown without the other side.
    assert market_chances(quotes) == {
        "over": MarketChance(0.5, 1), "under": MarketChance(0.5, 1),
    }


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ((-1, -9, 5), "skip"), ((3, -2, 5), "close"), ((9, 2, None), "consider"),
        ((9, 2, -1), "consider"), ((9, 2, 1), "strong"),
    ],
)
def test_verdicts(values, expected):
    assert verdict(*values) == expected


def test_credits_are_shared_over_the_rest_of_the_month():
    assert daily_share(480, dt.date(2025, 11, 25)) == 80
    assert daily_share(499, dt.date(2025, 12, 1)) == 16
    assert daily_share(5, dt.date(2025, 12, 31)) == 5
    assert daily_share(None, dt.date(2025, 12, 31)) == 0


def test_best_picks_are_loaded_before_popular_stats():
    best = {1: {Stat.STEALS}, 2: {Stat.POINTS}}

    assert choose_stats([1, 2], best, 0) == {}
    assert choose_stats([1, 2], best, 2) == best
    assert choose_stats([1, 2], best, 4) == {
        1: {Stat.STEALS, Stat.POINTS, Stat.REBOUNDS}, 2: {Stat.POINTS},
    }


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("P.J. Washington Jr.", "PJ Washington"),
        ("Nikola Jokić", "Nikola Jokic"),
        ("De'Aaron Fox", "DeAaron Fox"),
        ("Shai Gilgeous-Alexander", "Shai Gilgeous Alexander"),
    ],
)
def test_names_written_differently_match(one, other):
    assert plain_name(one) == plain_name(other)


def book(key, outcomes, title="Book A"):
    return {
        "key": title.lower(), "title": title,
        "markets": [{"key": key, "last_update": UPDATED, "outcomes": outcomes}],
    }


def fake_provider(
    session, player_outcomes, winner_prices=(-110, -110), requests=None, more_books=()
):
    game = session.scalars(select(Game).where(Game.date == TODAY)).one()
    home, away = game.home_team.full_name, game.away_team.full_name
    event = {
        "id": "event1", "commence_time": START.isoformat(), "home_team": home,
        "away_team": away,
    }

    def answer(request):
        if requests is not None:
            requests.append(request.url)
        if request.url.path.endswith("/events/event1/odds"):
            body = event | {"bookmakers": [book("player_points", player_outcomes), *more_books]}
        else:
            prices = zip((home, away), winner_prices, strict=True)
            outcomes = [{"name": name, "price": price} for name, price in prices]
            body = [event | {"bookmakers": [book("h2h", outcomes)]}]
        return httpx.Response(200, json=body, headers={"x-requests-remaining": "480"})

    return TheOddsApiClient("made-up-key", transport=httpx.MockTransport(answer))


def even_line(session):
    """A line about as likely to go over as under."""
    row = session.scalars(
        select(StatProjection)
        .join(Game)
        .where(
            Game.date == TODAY, StatProjection.stat == "points", StatProjection.projection > 25
        )
    ).first()
    return int(row.projection) + 0.5


def side(name, player, line, price):
    return {"name": name, "description": player, "point": line, "price": price}


def choose_points(session):
    """Make points for the first upcoming game the only best bet."""
    session.execute(update(StatProjection).values(best_bet_rank=None))
    row = session.scalars(
        select(StatProjection).join(Game).where(
            Game.date == TODAY, StatProjection.stat == "points"
        )
    ).first()
    row.best_bet_rank = 1
    session.commit()


def best_bets(client):  # noqa: F811
    response = client.get("/v2/predictions/best-bets")
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_odds_are_compared_with_predictions(client, session):  # noqa: F811
    choose_points(session)
    # The star is projected for about 40, so over 20.5 at even money is a gift.
    outcomes = [
        side("Over", "BBB 0", 20.5, 100), side("Under", "BBB 0", 20.5, -130),
        side("Over", "Somebody Else", 9.5, 100),
    ]
    requests = []
    result = sync_odds(session, fake_provider(session, outcomes, requests=requests), NOW)
    body = best_bets(client)

    assert (result.date, result.games, result.offers) == (TODAY, 1, 4)
    assert result.unknown_players == ["Somebody Else"]
    winner_request, player_request = requests
    assert winner_request.params["markets"] == "h2h"
    assert "player_points" in player_request.params["markets"].split(",")
    assert body["oddsLoadedAt"] is not None
    player, winner = body["valueBets"]
    assert (player["player"]["name"], player["pick"], player["line"]) == ("BBB 0", "over", 20.5)
    assert (player["americanOdds"], player["bookmaker"]) == (100, "Book A")
    assert (player["verdict"], player["stat"]) == ("consider", "points")
    assert player["valuePer100"] > player["cautiousValuePer100"] > 0
    # Over is 50% and under 56.5%, so without the margin over is 46.9%.
    assert player["marketChance"] == pytest.approx(0.4694, abs=1e-4)
    # Home teams win 64% here, and -110 only needs 52.4%.
    assert (winner["pick"], winner["isHome"], winner["player"]) == ("win", True, None)


def test_nothing_is_listed_when_the_prices_are_bad(client, session):  # noqa: F811
    choose_points(session)
    line = even_line(session)
    outcomes = [side("Over", "BBB 0", line, -300), side("Under", "BBB 0", line, -300)]
    sync_odds(session, fake_provider(session, outcomes, winner_prices=(-900, -900)), NOW)

    body = best_bets(client)

    assert body["valueBets"] == []
    assert body["oddsLoadedAt"] is not None


def test_questionable_players_are_not_suggested(client, session):  # noqa: F811
    load(session, injury("BBB 0", status="questionable"))
    choose_points(session)
    outcomes = [side("Over", "BBB 0", 20.5, 100)]
    sync_odds(session, fake_provider(session, outcomes, winner_prices=(-900, -900)), NOW)

    assert best_bets(client)["valueBets"] == []


def test_loading_again_replaces_old_odds(client, session):  # noqa: F811
    choose_points(session)
    for _ in range(2):
        sync_odds(session, fake_provider(session, [side("Over", "BBB 0", 20.5, 100)]), NOW)

    assert len(session.scalars(select(BettingOdds)).all()) == 3


def test_every_stat_can_be_requested():
    assert set(MARKETS) == set(Stat)


@pytest.mark.parametrize(
    ("status", "left", "message"),
    [(401, "12", "refused the key"), (401, "0", "used up"), (500, "12", "HTTP 500")],
)
def test_problems_are_explained_without_showing_the_key(status, left, message):
    headers = {"x-requests-remaining": left}
    transport = httpx.MockTransport(lambda _: httpx.Response(status, headers=headers))
    provider = TheOddsApiClient("made-up-key", transport=transport)

    with pytest.raises(ProviderError, match=message) as error:
        provider.fetch_winner_odds(NOW, NOW)
    assert "made-up-key" not in str(error.value)


def test_every_site_is_compared(client, session):  # noqa: F811
    choose_points(session)
    line = even_line(session) - 5
    prices = [side("Over", "BBB 0", line, -110), side("Under", "BBB 0", line, -110)]
    better = [side("Over", "BBB 0", line, 130), side("Under", "BBB 0", line, -160)]
    more = [book("player_points", prices, "Book B"), book("player_points", better, "Book C")]
    sync_odds(session, fake_provider(session, prices, more_books=more), NOW)

    response = client.get("/v2/predictions/best-bets/compare")
    found = {
        (item["bet"]["player"] or {}).get("name"): item for item in response.json()["data"]
    }
    bet, sites = found["BBB 0"]["bet"], found["BBB 0"]["sites"]

    assert response.json()["meta"]["totalItems"] == 2
    assert [(site["bookmaker"], site["overOdds"], site["underOdds"]) for site in sites] == [
        ("Book A", -110, -110), ("Book B", -110, -110), ("Book C", 130, -160),
    ]
    assert (bet["pick"], bet["bookmaker"], bet["americanOdds"]) == ("over", "Book C", 130)
    # Books A and B say 50% and C says 41.4%, so 47.1% on average. At +130 that pays.
    assert bet["marketChance"] == pytest.approx(0.4712, abs=1e-3)
    assert bet["marketValuePer100"] > 0
    assert bet["verdict"] == "strong"


def test_skips_are_listed_too(client, session):  # noqa: F811
    choose_points(session)
    line = even_line(session)
    outcomes = [side("Over", "BBB 0", line, -300), side("Under", "BBB 0", line, -300)]
    sync_odds(session, fake_provider(session, outcomes, winner_prices=(-900, -900)), NOW)

    data = client.get("/v2/predictions/best-bets/compare").json()["data"]

    assert [item["bet"]["verdict"] for item in data] == ["skip", "skip"]
