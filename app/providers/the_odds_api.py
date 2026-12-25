"""Sportsbook odds from The Odds API: https://the-odds-api.com

Its terms (dated 31 August 2026) allow storing and showing the odds, but not passing them
on as an API or data feed. The free plan has 500 credits a month.
"""

import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass

import httpx

from app.calculations.player_stats import Stat
from app.providers.base import ProviderError

BASE_URL = "https://api.the-odds-api.com/v4/sports/basketball_nba"
MARKETS = {
    Stat.POINTS: "player_points",
    Stat.REBOUNDS: "player_rebounds",
    Stat.ASSISTS: "player_assists",
    Stat.THREES: "player_threes",
    Stat.STEALS: "player_steals",
    Stat.BLOCKS: "player_blocks",
    Stat.TURNOVERS: "player_turnovers",
    Stat.FIELD_GOALS: "player_field_goals",
    Stat.FREE_THROWS: "player_frees_made",
    Stat.POINTS_REBOUNDS_ASSISTS: "player_points_rebounds_assists",
    Stat.POINTS_REBOUNDS: "player_points_rebounds",
    Stat.POINTS_ASSISTS: "player_points_assists",
    Stat.REBOUNDS_ASSISTS: "player_rebounds_assists",
    Stat.STEALS_BLOCKS: "player_blocks_steals",
}
STATS = {market: stat for stat, market in MARKETS.items()}


@dataclass(frozen=True)
class Offer:
    """One side of one bet at one sportsbook."""

    bookmaker: str
    # A team for game winners, otherwise a player.
    name: str
    american_odds: int
    updated_at: dt.datetime
    # These are only for player bets.
    stat: Stat | None = None
    side: str | None = None
    line: float | None = None


@dataclass(frozen=True)
class Event:
    provider_id: str
    start_time: dt.datetime
    home_team: str
    away_team: str
    offers: list[Offer]


class TheOddsApiClient:
    def __init__(self, api_key: str, *, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            timeout=30,
            transport=transport,
            params={"apiKey": api_key, "regions": "us", "oddsFormat": "american"},
        )
        # Known after the first request.
        self.credits_left: int | None = None

    def fetch_winner_odds(self, start: dt.datetime, end: dt.datetime) -> list[Event]:
        """Odds for who wins each game. Costs 1 credit."""
        events = self._get(
            "/odds",
            {"markets": "h2h", "commenceTimeFrom": _utc(start), "commenceTimeTo": _utc(end)},
        )
        try:
            return [
                Event(
                    provider_id=event["id"],
                    start_time=dt.datetime.fromisoformat(event["commence_time"]),
                    home_team=event["home_team"],
                    away_team=event["away_team"],
                    offers=[
                        Offer(book["title"], outcome["name"], odds, updated_at)
                        for book, market, outcome, odds, updated_at in _outcomes(event)
                        if market == "h2h"
                    ],
                )
                for event in events
            ]
        except (KeyError, TypeError, ValueError) as error:
            raise ProviderError("The Odds API sent unexpected data") from error

    def fetch_player_odds(self, event_id: str, stats: Iterable[Stat]) -> list[Offer]:
        """Player odds for one game. Costs 1 credit for each stat that has odds."""
        markets = ",".join(sorted(MARKETS[stat] for stat in stats))
        event = self._get(f"/events/{event_id}/odds", {"markets": markets}, missing={})
        try:
            return [
                Offer(
                    bookmaker=book["title"],
                    name=outcome["description"],
                    american_odds=odds,
                    updated_at=updated_at,
                    stat=STATS[market],
                    side=outcome["name"].lower(),
                    line=float(outcome["point"]),
                )
                for book, market, outcome, odds, updated_at in _outcomes(event)
                if market in STATS
                and outcome["name"] in ("Over", "Under")
                and outcome.get("description")
                and outcome.get("point") is not None
            ]
        except (KeyError, TypeError, ValueError) as error:
            raise ProviderError("The Odds API sent unexpected data") from error

    def _get(self, path: str, params: dict[str, str], missing=None):
        # Error messages never include the address, because it contains the key.
        try:
            response = self._http.get(BASE_URL + path, params=params)
        except httpx.TransportError as error:
            raise ProviderError(
                f"can't reach The Odds API ({type(error).__name__})"
            ) from None
        left = response.headers.get("x-requests-remaining")
        if left is not None:
            self.credits_left = int(float(left))
        if response.status_code == 404 and missing is not None:
            return missing
        if response.status_code == 401:
            if self.credits_left == 0:
                raise ProviderError("this month's free odds credits are used up")
            raise ProviderError("The Odds API refused the key. Check ODDS_API_KEY in .env")
        if not response.is_success:
            raise ProviderError(f"The Odds API request failed: HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError:
            raise ProviderError("The Odds API sent unexpected data") from None


def _outcomes(event: dict):
    for book in event.get("bookmakers", []):
        for market in book["markets"]:
            updated_at = dt.datetime.fromisoformat(market["last_update"])
            for outcome in market["outcomes"]:
                odds = round(outcome["price"])
                # American odds are never between -100 and 100.
                if abs(odds) >= 100:
                    yield book, market["key"], outcome, odds, updated_at


def _utc(time: dt.datetime) -> str:
    return time.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
