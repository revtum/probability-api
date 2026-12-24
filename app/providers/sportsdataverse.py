"""Player stats and injury reports from SportsDataverse, which collects them from ESPN.

The files are free to use with credit, under the CC BY 4.0 license:
https://github.com/sportsdataverse/sportsdataverse-data
"""

import datetime as dt

import httpx

from app.providers.base import (
    OUT,
    QUESTIONABLE,
    InjuryData,
    PlayerGameData,
    ProviderError,
)
from app.providers.parquet import ParquetError, read_parquet

BASE_URL = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"

# ESPN shortens some teams differently from the rest of the app.
TEAM_NAMES = {
    "GS": "GSW",
    "NO": "NOP",
    "NY": "NYK",
    "SA": "SAS",
    "UTAH": "UTA",
    "WSH": "WAS",
}
STATS = (
    "points",
    "field_goals_made",
    "field_goals_attempted",
    "free_throws_made",
    "free_throws_attempted",
    "offensive_rebounds",
    "defensive_rebounds",
    "assists",
    "steals",
    "blocks",
    "turnovers",
    "fouls",
)
GAME_COLUMNS = [
    "game_date",
    "team_abbreviation",
    "athlete_id",
    "athlete_display_name",
    "team_score",
    "minutes",
    "plus_minus",
    *STATS,
]
INJURY_COLUMNS = [
    "as_of_date",
    "athlete_id",
    "athlete_display_name",
    "status",
    "detail_type",
    "detail_return_date",
]
STATUSES = {"Out": OUT, "Suspension": OUT, "Day-To-Day": QUESTIONABLE}


class SportsDataverseClient:
    name = "espn"

    def __init__(self, *, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(timeout=60, follow_redirects=True, transport=transport)

    def fetch_player_games(self, season: int) -> list[PlayerGameData]:
        """Every player who got on court. Their files are named by the year a season ends."""
        path = f"espn_nba_player_boxscores/player_box_{season + 1}.parquet"
        rows = self._fetch(path, GAME_COLUMNS)
        if rows is None:
            raise ProviderError(f"SportsDataverse has no player stats for season {season}")
        return [
            PlayerGameData(
                date=_date(row["game_date"]),
                team=TEAM_NAMES.get(row["team_abbreviation"], row["team_abbreviation"]),
                player_provider_id=str(row["athlete_id"]),
                player_name=row["athlete_display_name"],
                team_score=row["team_score"],
                stats={name: row[name] or 0 for name in STATS}
                | {
                    "minutes": round(row["minutes"]),
                    # Sent as text, such as "+7".
                    "plus_minus": int(float(row["plus_minus"] or 0)),
                },
            )
            for row in rows
            if row["minutes"]
        ]

    def fetch_injuries(self, season: int) -> list[InjuryData]:
        """Every morning's injury report. Empty for seasons before 2026-27."""
        path = f"espn_nba_injuries/injuries_{season + 1}.parquet"
        reports = {}
        for row in self._fetch(path, INJURY_COLUMNS) or []:
            status = STATUSES.get(row["status"])
            if status is None:
                continue
            is_suspended = row["status"] == "Suspension"
            data = InjuryData(
                date=_date(row["as_of_date"]),
                player_provider_id=str(row["athlete_id"]),
                player_name=row["athlete_display_name"],
                status=status,
                reason="Suspension" if is_suspended else row["detail_type"],
                return_date=_optional_date(row["detail_return_date"]),
            )
            key = (data.date, data.player_provider_id)
            # A player with two injuries is out if either of them says so.
            if key not in reports or status == OUT:
                reports[key] = data
        return list(reports.values())

    def _fetch(self, path: str, columns: list[str]) -> list[dict] | None:
        try:
            response = self._http.get(f"{BASE_URL}/{path}")
        except httpx.TransportError as error:
            raise ProviderError(
                f"can't reach SportsDataverse ({type(error).__name__})"
            ) from error
        if response.status_code == 404:
            return None
        if not response.is_success:
            raise ProviderError(f"SportsDataverse request failed: HTTP {response.status_code}")
        try:
            table = read_parquet(response.content, columns)
        except ParquetError as error:
            raise ProviderError(f"SportsDataverse sent an unexpected file: {error}") from error
        return [dict(zip(columns, row, strict=True)) for row in zip(*table.values(), strict=True)]


def _date(days: int) -> dt.date:
    """Dates are stored as the number of days since 1 January 1970."""
    return dt.date(1970, 1, 1) + dt.timedelta(days=days)


def _optional_date(text: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat(text) if text else None
    except ValueError:
        return None
