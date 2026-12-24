"""Tests for the BALLDONTLIE client. A fake server answers, so no internet is used.

The game below copies the shape of the example in the provider's documentation.
"""

from datetime import UTC, date, datetime

import httpx
import pytest

from app.providers.balldontlie import SECONDS_BETWEEN_REQUESTS, BalldontlieClient
from app.providers.base import ProviderError, SeasonType

CAVALIERS = {
    "id": 6,
    "conference": "East",
    "division": "Central",
    "city": "Cleveland",
    "name": "Cavaliers",
    "full_name": "Cleveland Cavaliers",
    "abbreviation": "CLE",
}
HORNETS = {
    "id": 4,
    "conference": "East",
    "division": "Southeast",
    "city": "Charlotte",
    "name": "Hornets",
    "full_name": "Charlotte Hornets",
    "abbreviation": "CHA",
}


def raw_game(game_id=15907925, **changes):
    return {
        "id": game_id,
        "date": "2025-01-05",
        "season": 2024,
        "status": "Final",
        "status_state": "final",
        "home_team_score": 115,
        "visitor_team_score": 105,
        "datetime": "2025-01-05T23:00:00.000Z",
        "home_team": CAVALIERS,
        "visitor_team": HORNETS,
    } | changes


class FakeTime:
    """A clock that jumps forward instead of really waiting."""

    def __init__(self):
        self.now = 1000.0
        self.waits = []

    def sleep(self, seconds):
        self.waits.append(seconds)
        self.now += seconds


def make_client(respond, fake_time=None):
    fake_time = fake_time or FakeTime()
    return BalldontlieClient(
        "test-key",
        transport=httpx.MockTransport(respond),
        sleep=fake_time.sleep,
        clock=lambda: fake_time.now,
    )


def page(games, next_cursor=None):
    return httpx.Response(200, json={"data": games, "meta": {"next_cursor": next_cursor}})


def only_regular(games):
    """Answer regular-season requests with these games and others with none."""

    def respond(request):
        is_regular = request.url.params["season_type"] == "regular"
        return page(games if is_regular else [])

    return respond


def test_reads_a_finished_game():
    [game] = make_client(only_regular([raw_game()])).fetch_season(2024).games

    assert game.provider_id == "15907925"
    assert game.season == 2024
    assert game.season_type == SeasonType.REGULAR
    assert game.date == date(2025, 1, 5)
    assert game.start_time == datetime(2025, 1, 5, 23, tzinfo=UTC)
    assert game.status == "final"
    assert (game.home_score, game.away_score) == (115, 105)
    assert game.home_team.provider_id == "6"
    assert game.home_team.full_name == "Cleveland Cavaliers"
    assert game.away_team.abbreviation == "CHA"


def test_sends_key_and_filters():
    requests = []

    def respond(request):
        requests.append(request)
        return page([raw_game()])

    make_client(respond).fetch_season(2024)

    assert requests[0].headers["Authorization"] == "test-key"
    assert requests[0].url.params["seasons[]"] == "2024"
    assert requests[0].url.params["per_page"] == "100"
    assert [request.url.params["season_type"] for request in requests] == [
        "regular",
        "ist",
        "playin",
        "playoffs",
    ]


def test_follows_every_page():
    def respond(request):
        if request.url.params["season_type"] != "regular":
            return page([])
        if request.url.params.get("cursor") == "77":
            return page([raw_game(2)])
        return page([raw_game(1)], next_cursor=77)

    games = make_client(respond).fetch_season(2024).games

    assert [game.provider_id for game in games] == ["1", "2"]


def test_cup_game_also_listed_as_regular_stays_regular():
    def respond(request):
        answers = {"regular": [raw_game(1)], "ist": [raw_game(1), raw_game(2)]}
        return page(answers.get(request.url.params["season_type"], []))

    games = make_client(respond).fetch_season(2024).games

    assert [(game.provider_id, game.season_type) for game in games] == [
        ("1", SeasonType.REGULAR),
        ("2", SeasonType.CUP),
    ]


def test_unfinished_game_has_no_score():
    unfinished = raw_game(status_state="scheduled", home_team_score=0, visitor_team_score=0)

    [game] = make_client(only_regular([unfinished])).fetch_season(2024).games

    assert game.home_score is None
    assert game.away_score is None


@pytest.mark.parametrize("scores", [(0, 0), (100, 100), (None, None)])
def test_impossible_final_score_is_skipped_and_reported(scores):
    bad = raw_game(9, home_team_score=scores[0], visitor_team_score=scores[1])

    result = make_client(only_regular([raw_game(1), bad])).fetch_season(2024)

    assert [game.provider_id for game in result.games] == ["1"]
    assert result.skipped_ids == ["9"]


def test_stays_under_the_request_limit():
    fake_time = FakeTime()

    make_client(only_regular([raw_game()]), fake_time).fetch_season(2024)

    # Four requests, so three waits. Five a minute means at least 12 seconds.
    assert fake_time.waits == [SECONDS_BETWEEN_REQUESTS] * 3
    assert SECONDS_BETWEEN_REQUESTS >= 12


@pytest.mark.parametrize("status", [429, 500, 503])
def test_retries_temporary_failures(status):
    answers = [httpx.Response(status), page([raw_game()])]

    def respond(request):
        return answers.pop(0) if answers else page([])

    assert len(make_client(respond).fetch_season(2024).games) == 1


def test_retries_a_dropped_connection():
    calls = []

    def respond(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ConnectError("connection dropped")
        return only_regular([raw_game()])(request)

    assert len(make_client(respond).fetch_season(2024).games) == 1


def test_gives_up_after_repeated_failures():
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(503)

    with pytest.raises(ProviderError, match="503"):
        make_client(respond).fetch_season(2024)
    assert len(calls) == 4


def test_rejected_key_is_explained_without_retrying():
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(401)

    with pytest.raises(ProviderError, match="BALLDONTLIE_API_KEY") as error:
        make_client(respond).fetch_season(2024)
    assert len(calls) == 1
    assert "test-key" not in str(error.value)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={"data": [{"id": 1}], "meta": {}}),
    ],
)
def test_unexpected_response_is_an_error(response):
    with pytest.raises(ProviderError, match="unexpected"):
        make_client(lambda request: response).fetch_season(2024)


def test_empty_season_is_an_error():
    with pytest.raises(ProviderError, match="no games"):
        make_client(lambda request: page([])).fetch_season(2024)
