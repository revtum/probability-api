"""Tests for the v2 API, the version made for frontends. All data is made up."""

from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from app.database.connection import get_session
from app.main import app
from app.predictions.model_file import load_report
from app.providers.base import SeasonType
from app.routes.dependencies import get_today
from app.sync.nba import sync_season
from tests.helpers import AAA, BBB, CCC, FakeProvider, game
from tests.test_predictions_api import REPORT

GAMES = [
    game("1", AAA, BBB, 110, 100, date=date(2025, 1, 1),
         start_time=datetime(2025, 1, 2, 0, 30, tzinfo=UTC)),
    game("2", BBB, AAA, 100, 90, date=date(2025, 1, 2)),
    game("3", CCC, AAA, 95, 105, date=date(2025, 1, 3)),
    game("4", AAA, CCC, 120, 80, date=date(2025, 1, 4)),
    game("5", AAA, BBB, None, None, date=date(2025, 1, 9), status="scheduled"),
    game("6", BBB, CCC, None, None, date=date(2025, 1, 10), status="scheduled"),
    game("7", CCC, BBB, None, None, date=date(2025, 1, 5), status="suspended"),
    game("8", BBB, CCC, 99, 98, date=date(2025, 5, 1), season_type=SeasonType.PLAYOFFS),
]


@pytest.fixture
def empty_client(session):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[load_report] = lambda: REPORT
    app.dependency_overrides[get_today] = lambda: date(2025, 1, 6)
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def client(empty_client, session):
    sync_season(session, FakeProvider(GAMES), 2024)
    return empty_client


def data(client, url, **params):
    response = client.get(url, params=params)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def team_id(client, abbreviation):
    teams = data(client, "/v2/teams")
    return next(team["id"] for team in teams if team["abbreviation"] == abbreviation)


def match_id(client, day, **params):
    return data(client, "/v2/matches", dateFrom=day, dateTo=day, **params)[0]["id"]


# --- Matches


def test_match_summary_shape(client):
    match = data(client, "/v2/matches")[0]

    assert match == {
        "id": match["id"],
        "sport": "basketball",
        "competition": {"id": "nba", "name": "NBA"},
        "season": {"year": 2024, "label": "2024-25"},
        "stage": "regular_season",
        "status": "finished",
        "gameDate": "2025-01-01",
        "startsAt": "2025-01-02T00:30:00Z",
        "home": {
            "id": team_id(client, "AAA"),
            "name": "Test AAA",
            "shortName": "AAA",
            "abbreviation": "AAA",
            "score": 110,
        },
        "away": {
            "id": team_id(client, "BBB"),
            "name": "Test BBB",
            "shortName": "BBB",
            "abbreviation": "BBB",
            "score": 100,
        },
        "winner": "home",
    }


def test_unplayed_match_has_no_score_or_winner(client):
    match = data(client, "/v2/matches", status="scheduled")[0]

    assert match["home"]["score"] is None
    assert match["winner"] is None
    assert match["startsAt"] is None


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"status": "finished"}, 5),
        ({"status": "postponed"}, 1),  # the provider calls it "suspended"
        ({"status": "unknown"}, 0),
        ({"stage": "playoffs"}, 1),
        ({"season": 2023}, 0),
        ({"dateFrom": "2025-01-03", "dateTo": "2025-01-05"}, 3),
    ],
)
def test_match_filters(client, params, expected):
    body = client.get("/v2/matches", params=params).json()

    assert body["meta"]["totalItems"] == expected
    assert len(body["data"]) == expected


def test_match_team_filter(client):
    assert len(data(client, "/v2/matches", teamId=team_id(client, "AAA"))) == 5


def test_newest_first(client):
    dates = [item["gameDate"] for item in data(client, "/v2/matches", sort="-startsAt")]

    assert dates == sorted(dates, reverse=True)


def test_pages(client):
    body = client.get("/v2/matches", params={"page": 2, "pageSize": 3}).json()

    assert body["meta"] == {"page": 2, "pageSize": 3, "totalItems": 8, "totalPages": 3}
    assert [item["gameDate"] for item in body["data"]] == [
        "2025-01-04",
        "2025-01-05",
        "2025-01-09",
    ]


def test_scheduled_match_detail(client):
    match = data(client, f"/v2/matches/{match_id(client, '2025-01-09')}")

    assert match["status"] == "scheduled"
    form = match["form"]["home"]
    assert [item["result"] for item in form] == ["win", "win", "loss", "win"]
    assert form[0]["opponent"]["abbreviation"] == "CCC"
    assert (form[0]["teamScore"], form[0]["opponentScore"], form[0]["isHome"]) == (120, 80, True)
    assert match["headToHead"]["gamesPlayed"] == 2
    assert (match["headToHead"]["homeWins"], match["headToHead"]["awayWins"]) == (1, 1)
    assert match["headToHead"]["recentMatches"][0]["gameDate"] == "2025-01-02"
    chances = match["prediction"]
    assert chances["homeWinProbability"] > 0.5
    assert chances["homeWinProbability"] + chances["awayWinProbability"] == pytest.approx(1)
    assert match["predictionBasis"]["gamesUsed"] == 5


def test_finished_match_detail_only_uses_earlier_games(client):
    match = data(client, f"/v2/matches/{match_id(client, '2025-01-03')}")

    assert [item["gameDate"] for item in match["form"]["away"]] == ["2025-01-02", "2025-01-01"]
    assert match["form"]["home"] == []
    assert match["headToHead"] == {
        "gamesPlayed": 0, "homeWins": 0, "awayWins": 0, "recentMatches": [],
    }
    assert match["prediction"] is None
    assert match["predictionBasis"] is None


# --- Teams


def test_team_list(client):
    body = client.get("/v2/teams").json()

    assert body["meta"]["totalItems"] == 3
    assert body["data"][0] == {
        "id": body["data"][0]["id"],
        "name": "Test AAA",
        "shortName": "AAA",
        "abbreviation": "AAA",
        "city": "Test",
        "conference": "East",
        "division": None,
    }
    assert client.get("/v2/teams", params={"conference": "West"}).json()["data"] == []


def test_team_profile(client):
    team = data(client, f"/v2/teams/{team_id(client, 'AAA')}")

    assert team["season"] == {"year": 2024, "label": "2024-25"}
    assert team["record"] == {"wins": 3, "losses": 1, "gamesPlayed": 4, "winRate": 0.75}
    assert team["homeRecord"]["wins"] == 2
    assert team["awayRecord"] == {"wins": 1, "losses": 1, "gamesPlayed": 2, "winRate": 0.5}
    assert team["scoring"] == {
        "pointsPerGame": 106.2,
        "pointsAllowedPerGame": 93.8,
        "averagePointDifference": 12.5,
    }
    assert team["streak"] == {"result": "win", "length": 2}
    assert team["currentRating"] > 1500
    assert team["recentForm"][0]["gameDate"] == "2025-01-04"
    assert team["nextMatch"]["gameDate"] == "2025-01-09"


def test_team_profile_for_a_season_without_games(client):
    team = data(client, f"/v2/teams/{team_id(client, 'AAA')}", season=2023)

    assert team["record"]["winRate"] is None
    assert team["scoring"]["pointsPerGame"] is None
    assert team["streak"] is None
    assert team["recentForm"] == []


# --- Standings, home and analytics


def test_standings(client):
    standings = data(client, "/v2/standings")

    assert standings["season"]["label"] == "2024-25"
    [east] = standings["conferences"]
    assert east["name"] == "East"
    rows = [
        (row["rank"], row["team"]["abbreviation"], row["wins"], row["losses"], row["gamesBehind"])
        for row in east["teams"]
    ]
    # The playoff game isn't counted.
    assert rows == [(1, "AAA", 3, 1, 0.0), (2, "BBB", 1, 1, 1.0), (3, "CCC", 0, 2, 2.0)]
    assert east["teams"][0]["lastTen"] == {"wins": 3, "losses": 1}


def test_home_has_everything_in_one_response(client):
    home = data(client, "/v2/home", resultsLimit=2)

    assert [item["gameDate"] for item in home["latestResults"]] == ["2025-05-01", "2025-01-04"]
    assert [item["gameDate"] for item in home["upcomingMatches"]] == ["2025-01-09", "2025-01-10"]
    assert home["upcomingMatches"][0]["prediction"]["homeWinProbability"] > 0.5
    assert home["standings"][0]["teams"][0]["team"]["abbreviation"] == "AAA"
    assert home["predictionBasis"]["trackRecord"][0]["gamesTested"] == 1300
    assert home["dataUpdatedAt"].endswith("Z")


def test_analytics(client):
    body = data(client, "/v2/analytics/teams", sort="-pointsPerGame")

    assert body["stage"] == "regular_season"
    assert body["league"] == {
        "gamesPlayed": 4,
        "pointsPerTeamPerGame": 100.0,  # 800 points / 8 team games
        "homeWinRate": 0.75,
    }
    assert [row["team"]["abbreviation"] for row in body["teams"]] == ["AAA", "BBB", "CCC"]
    assert body["teams"][0]["averagePointDifference"] == 12.5
    ascending = data(client, "/v2/analytics/teams", sort="pointsPerGame")
    assert ascending["teams"][0]["team"]["abbreviation"] == "CCC"


def test_analytics_for_playoffs(client):
    body = data(client, "/v2/analytics/teams", stage="playoffs")

    assert [row["team"]["abbreviation"] for row in body["teams"]] == ["BBB", "CCC"]


# --- Predictions


def test_matchup(client):
    params = {"homeTeamId": team_id(client, "AAA"), "awayTeamId": team_id(client, "CCC")}

    body = data(client, "/v2/predictions/matchup", **params)

    assert body["home"]["shortName"] == "AAA"
    assert body["isNeutralVenue"] is False
    assert body["prediction"]["homeWinProbability"] > 0.5
    assert body["prediction"]["homeGamesUsed"] == 4
    assert "estimate" in body["predictionBasis"]["note"].lower()


def test_v1_and_v2_give_the_same_probability(client):
    home, away = team_id(client, "AAA"), team_id(client, "CCC")
    old = client.get(
        "/v1/nba/predictions", params={"home_team_id": home, "away_team_id": away}
    ).json()
    new = data(client, "/v2/predictions/matchup", homeTeamId=home, awayTeamId=away)

    assert old["home"]["win_probability"] == new["prediction"]["homeWinProbability"]


def test_model(empty_client):
    body = data(empty_client, "/v2/predictions/model")

    assert body["settings"]["kFactor"] == 20
    assert body["tuningSeasons"][0] == {"year": 2022, "label": "2022-23"}
    assert body["evaluations"][0]["gamesTested"] == 1300
    assert body["evaluations"][0]["model"] == {
        "accuracy": 0.6, "logLoss": 0.65, "brierScore": 0.23,
    }


# --- Errors


@pytest.mark.parametrize(
    ("url", "field"),
    [
        ("/v2/matches?seasn=2024", "seasn"),
        ("/v2/matches?page_size=5", "page_size"),
        ("/v2/matches?pageSize=101", "pageSize"),
        ("/v2/matches?page=0", "page"),
        ("/v2/matches?sort=color", "sort"),
        ("/v2/matches?status=final", "status"),
        ("/v2/matches?dateFrom=2025-02-01&dateTo=2025-01-01", "dateFrom"),
        ("/v2/matches/abc", "matchId"),
        ("/v2/matches/1?extra=1", "extra"),
        ("/v2/predictions/model?extra=1", "extra"),
        ("/v2/predictions/matchup?homeTeamId=1", "awayTeamId"),
        ("/v2/predictions/matchup?homeTeamId=1&awayTeamId=1", "awayTeamId"),
    ],
)
def test_invalid_parameters_name_the_field(client, url, field):
    response = client.get(url)

    assert response.status_code == 422
    body = response.json()
    assert list(body) == ["error"]
    assert body["error"]["code"] == "invalid_parameter"
    assert body["error"]["fields"][0]["name"] == field
    assert body["error"]["fields"][0]["message"]


@pytest.mark.parametrize(
    "url",
    [
        "/v2/matches/999999",
        "/v2/matches/99999999999",
        "/v2/teams/999999",
        "/v2/predictions/matchup?homeTeamId=1&awayTeamId=999999",
        "/v2/nothing-here",
    ],
)
def test_missing_things_return_404(client, url):
    response = client.get(url)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert response.json()["error"]["fields"] == []


@pytest.mark.parametrize("url", ["/v2/home", "/v2/standings", "/v2/analytics/teams"])
def test_empty_database_returns_503(empty_client, url):
    response = empty_client.get(url)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"


def test_v1_errors_keep_detail_and_gain_error(client):
    invalid = client.get("/v1/nba/games?limit=999").json()
    missing = client.get("/v1/nba/teams/999999/record?season=2024").json()

    assert invalid["detail"][0]["type"] == "less_than_equal"
    assert invalid["error"]["fields"][0]["name"] == "limit"
    assert missing["detail"] == "No team has this id"
    assert missing["error"]["code"] == "not_found"


def test_unexpected_failures_are_json_without_details():
    def broken():
        raise RuntimeError("secret details")

    app.dependency_overrides[get_session] = broken
    try:
        response = TestClient(app, raise_server_exceptions=False).get("/v2/teams")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret" not in response.text


# --- Browser access


def test_local_frontend_may_read_responses(client):
    allowed = client.get("/v2/teams", headers={"Origin": "http://localhost:3000"})
    other = client.get("/v2/teams", headers={"Origin": "https://example.com"})

    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in other.headers
