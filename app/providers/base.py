"""The common format every data provider is converted into.

The rest of the app only uses these classes, so changing provider means writing
one new client, not rewriting the app.
"""

import datetime as dt
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

FINAL = "final"
SCHEDULED = "scheduled"

# Injury report statuses.
OUT = "out"
QUESTIONABLE = "questionable"


class ProviderError(Exception):
    """The provider could not give us usable data."""


class SeasonType(StrEnum):
    REGULAR = "regular"
    # NBA Cup games that don't count toward the regular season, such as the final.
    CUP = "cup"
    PLAYIN = "playin"
    PLAYOFFS = "playoffs"


@dataclass(frozen=True)
class TeamData:
    provider_id: str
    full_name: str
    city: str
    name: str
    abbreviation: str
    conference: str | None
    division: str | None


@dataclass(frozen=True)
class GameData:
    provider_id: str
    season: int
    season_type: SeasonType
    date: dt.date
    start_time: dt.datetime | None
    status: str
    home_team: TeamData
    away_team: TeamData
    home_score: int | None
    away_score: int | None


@dataclass(frozen=True)
class SeasonData:
    games: list[GameData]
    # Finished games left out because their score was impossible.
    skipped_ids: list[str]


@dataclass(frozen=True)
class PlayerGameData:
    """One player's stats in one game they played in."""

    date: dt.date
    team: str
    player_provider_id: str
    player_name: str
    # The team's final score, for checking that this is the right game.
    team_score: int
    # Named like the columns of PlayerGame.
    stats: dict[str, int]


@dataclass(frozen=True)
class InjuryData:
    date: dt.date
    player_provider_id: str
    player_name: str
    status: str
    reason: str | None
    return_date: dt.date | None


class PlayerProvider(Protocol):
    name: str

    def fetch_player_games(self, season: int) -> list[PlayerGameData]: ...

    def fetch_injuries(self, season: int) -> list[InjuryData]: ...


class NbaProvider(Protocol):
    """Like a Java interface: any class with these members can be used."""

    name: str

    def fetch_season(self, season: int) -> SeasonData: ...
