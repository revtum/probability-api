"""Client for the BALLDONTLIE NBA API. Documentation: https://nba.balldontlie.io"""

import datetime as dt
import time
from collections.abc import Callable, Iterator

import httpx
from pydantic import BaseModel, ValidationError

from app.providers.base import (
    FINAL,
    GameData,
    ProviderError,
    SeasonData,
    SeasonType,
    TeamData,
)

BASE_URL = "https://api.balldontlie.io/v1"
# The free plan allows 5 requests a minute: one every 12 seconds, plus a margin.
SECONDS_BETWEEN_REQUESTS = 12.5
# How long to wait before the second, third and fourth attempts.
RETRY_WAITS = (15, 30, 60)
TEMPORARY_ERRORS = {429, 500, 502, 503, 504}

# Responses don't say which type a game is, so each type is requested separately.
# Regular comes first: a cup game that is also listed there counts as regular.
SEASON_TYPES = (
    ("regular", SeasonType.REGULAR),
    ("ist", SeasonType.CUP),
    ("playin", SeasonType.PLAYIN),
    ("playoffs", SeasonType.PLAYOFFS),
)


# These classes describe the provider's JSON. Pydantic rejects anything else.
class _RawTeam(BaseModel):
    id: int
    full_name: str
    city: str
    name: str
    abbreviation: str
    conference: str | None = None
    division: str | None = None


class _RawGame(BaseModel):
    id: int
    date: dt.date
    season: int
    status_state: str
    datetime: dt.datetime | None = None
    home_team_score: int | None = None
    visitor_team_score: int | None = None
    home_team: _RawTeam
    visitor_team: _RawTeam


class _Meta(BaseModel):
    next_cursor: int | None = None


class _Page(BaseModel):
    data: list[_RawGame]
    meta: _Meta


class BalldontlieClient:
    name = "balldontlie"

    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        # Tests replace transport, sleep and clock to avoid the internet and waiting.
        self._http = httpx.Client(
            headers={"Authorization": api_key}, timeout=30, transport=transport
        )
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None

    def fetch_season(self, season: int) -> SeasonData:
        """Fetch every game of a season except preseason."""
        games: dict[int, GameData] = {}
        skipped: dict[int, None] = {}
        for provider_type, season_type in SEASON_TYPES:
            for raw in self._fetch_games(season, provider_type):
                if raw.id in games or raw.id in skipped:
                    continue
                if raw.status_state == FINAL and not _has_possible_score(raw):
                    skipped[raw.id] = None
                    continue
                games[raw.id] = _to_game(raw, season_type)
        if not games:
            raise ProviderError(f"BALLDONTLIE returned no games for season {season}")
        return SeasonData(
            games=list(games.values()), skipped_ids=[str(game_id) for game_id in skipped]
        )

    def _fetch_games(self, season: int, provider_type: str) -> Iterator[_RawGame]:
        cursor = None
        while True:
            params = {"seasons[]": season, "season_type": provider_type, "per_page": 100}
            if cursor is not None:
                params["cursor"] = cursor
            response = self._get("/games", params)
            try:
                page = _Page.model_validate_json(response.content)
            except ValidationError as error:
                first = error.errors()[0]
                raise ProviderError(
                    f"BALLDONTLIE sent an unexpected response: {first['msg']} "
                    f"at {first['loc']}"
                ) from error
            yield from page.data
            if page.meta.next_cursor is None:
                return
            if page.meta.next_cursor == cursor:
                raise ProviderError("BALLDONTLIE sent an unexpected repeated page")
            cursor = page.meta.next_cursor

    def _get(self, path: str, params: dict) -> httpx.Response:
        """Send a request, trying again if the problem looks temporary."""
        problem = ""
        for wait in (0, *RETRY_WAITS):
            if wait:
                self._sleep(wait)
            self._stay_under_rate_limit()
            try:
                response = self._http.get(BASE_URL + path, params=params)
            except httpx.TransportError as error:
                problem = f"connection problem ({type(error).__name__})"
                continue
            if response.status_code == 401:
                raise ProviderError(
                    "BALLDONTLIE rejected the API key. Check BALLDONTLIE_API_KEY in .env"
                )
            if response.is_success:
                return response
            problem = f"HTTP {response.status_code}"
            if response.status_code not in TEMPORARY_ERRORS:
                break
        raise ProviderError(f"BALLDONTLIE request failed: {problem}")

    def _stay_under_rate_limit(self) -> None:
        if self._last_request is not None:
            remaining = self._last_request + SECONDS_BETWEEN_REQUESTS - self._clock()
            if remaining > 0:
                self._sleep(remaining)
        self._last_request = self._clock()


def _has_possible_score(raw: _RawGame) -> bool:
    """A finished NBA game has two scores above zero and no tie."""
    home, away = raw.home_team_score, raw.visitor_team_score
    return bool(home and away and home > 0 and away > 0 and home != away)


def _to_game(raw: _RawGame, season_type: SeasonType) -> GameData:
    # Unfinished games come with scores of 0, which would look like real results.
    is_final = raw.status_state == FINAL
    return GameData(
        provider_id=str(raw.id),
        season=raw.season,
        season_type=season_type,
        date=raw.date,
        start_time=raw.datetime,
        status=raw.status_state,
        home_team=_to_team(raw.home_team),
        away_team=_to_team(raw.visitor_team),
        home_score=raw.home_team_score if is_final else None,
        away_score=raw.visitor_team_score if is_final else None,
    )


def _to_team(raw: _RawTeam) -> TeamData:
    return TeamData(
        provider_id=str(raw.id),
        full_name=raw.full_name,
        city=raw.city,
        name=raw.name,
        abbreviation=raw.abbreviation,
        conference=(raw.conference or "").strip() or None,
        division=(raw.division or "").strip() or None,
    )
