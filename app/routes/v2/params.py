"""Query parameters for v2. Unknown parameters are errors, so typing mistakes show up."""

import datetime as dt
from typing import Annotated, Literal

from fastapi import HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from sqlalchemy.orm import Session

from app.calculations.player_stats import Stat
from app.database import queries
from app.database.models import Team
from app.predictions.service import NoGamesError
from app.schemas.v2.common import MatchStatus, PageMeta, Stage

# The largest number that fits the database's ID column.
MAX_ID = 2_147_483_647

MatchId = Annotated[int, Path(alias="matchId")]
TeamId = Annotated[int, Path(alias="teamId")]
SeasonYear = Annotated[
    int, Field(ge=1946, le=2100, description="Year the season started: 2024 means 2024-25.")
]


class NoParams(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, extra="forbid")


def _read_ids(value: str) -> set[int]:
    return {int(item) for item in value.split(",") if item}


class LineupMarks(NoParams):
    """What the user knows about who plays."""

    out: str = Field(
        "",
        max_length=400,
        pattern=r"^(\d{1,9}(,\d{1,9})*)?$",
        description="Player IDs you know are out, such as 12,57.",
    )
    playing: str = Field(
        "",
        max_length=400,
        pattern=r"^(\d{1,9}(,\d{1,9})*)?$",
        description="Player IDs you know are playing. out wins if a player is in both.",
    )

    @property
    def out_ids(self) -> set[int]:
        return _read_ids(self.out)

    @property
    def playing_ids(self) -> set[int]:
        return _read_ids(self.playing) - self.out_ids


class PageParams(NoParams):
    page: int = Field(1, ge=1, le=100_000)
    page_size: int = Field(20, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    def meta(self, total: int) -> PageMeta:
        return PageMeta(
            page=self.page,
            page_size=self.page_size,
            total_items=total,
            # Rounds up, so 21 items at 20 a page make 2 pages.
            total_pages=-(-total // self.page_size),
        )


class MatchParams(PageParams):
    season: SeasonYear | None = None
    stage: Stage | None = None
    status: MatchStatus | None = None
    team_id: int | None = Field(None, ge=1, le=MAX_ID)
    date_from: dt.date | None = Field(None, description="First gameDate to include.")
    date_to: dt.date | None = Field(None, description="Last gameDate to include.")
    sort: Literal["startsAt", "-startsAt"] = Field(
        "startsAt", description='"-startsAt" puts the newest first.'
    )


class TeamListParams(PageParams):
    page_size: int = Field(100, ge=1, le=100)
    conference: str | None = Field(None, description='For the NBA, "East" or "West".')


class SeasonParams(NoParams):
    season: SeasonYear | None = Field(None, description="Defaults to the latest season.")


class AnalyticsParams(SeasonParams):
    stage: Stage = Stage.REGULAR_SEASON
    sort: Literal[
        "winRate", "-winRate",
        "pointsPerGame", "-pointsPerGame",
        "pointsAllowedPerGame", "-pointsAllowedPerGame",
        "averagePointDifference", "-averagePointDifference",
        "currentRating", "-currentRating",
    ] = Field("-winRate", description='"-" in front means highest first.')  # fmt: skip


class HomeParams(NoParams):
    results_limit: int = Field(10, ge=1, le=20)
    upcoming_limit: int = Field(10, ge=1, le=20)


class UpcomingParams(PageParams, LineupMarks):
    team_id: int | None = Field(None, ge=1, le=MAX_ID)
    date_from: dt.date | None = Field(None, description="Defaults to today in New York.")
    date_to: dt.date | None = Field(None, description="Last gameDate to include.")
    sort: Literal["startsAt", "-confidence"] = Field(
        "startsAt", description='"-confidence" puts the strongest picks first.'
    )


class CheckedParams(NoParams):
    season: SeasonYear | None = Field(
        None, description="Defaults to every season not used for tuning."
    )
    team_id: int | None = Field(None, ge=1, le=MAX_ID)


class HistoryParams(PageParams, CheckedParams):
    result: Literal["correct", "wrong"] | None = None
    min_confidence: float = Field(0.5, ge=0.5, le=1)
    sort: Literal["startsAt", "-startsAt", "confidence", "-confidence"] = "-startsAt"


class UpcomingStatsParams(PageParams):
    stat: Stat | None = Field(None, description="Defaults to every stat.")
    date_from: dt.date | None = Field(None, description="Defaults to today in New York.")
    date_to: dt.date | None = Field(None, description="Last gameDate to include.")
    team_id: int | None = Field(None, ge=1, le=MAX_ID)
    match_id: int | None = Field(None, ge=1, le=MAX_ID)
    player: str | None = Field(None, max_length=50, description="Part of a player's name.")
    sort: Literal["startsAt", "-confidence", "-projection"] = Field(
        "-confidence", description='"-confidence" puts the strongest picks first.'
    )


class StatsPerformanceParams(NoParams):
    season: SeasonYear | None = Field(
        None, description="Defaults to every season not used for tuning."
    )


class StatsHistoryParams(PageParams, StatsPerformanceParams):
    stat: Stat | None = Field(None, description="Defaults to every stat.")
    team_id: int | None = Field(None, ge=1, le=MAX_ID)
    player: str | None = Field(None, max_length=50, description="Part of a player's name.")
    result: Literal["correct", "wrong"] | None = None
    min_confidence: float = Field(0.5, ge=0.5, le=1)
    sort: Literal["startsAt", "-startsAt", "-confidence"] = "-startsAt"


HIDDEN_BET = rf"\d{{1,9}}:({'|'.join(Stat)})"


class RosterParams(NoParams):
    date: dt.date = Field(description="A gameDate.")


class DayParams(NoParams):
    date: dt.date | None = Field(
        None, description="Defaults to the next day with games, from today in New York."
    )


class BestBetsParams(DayParams, LineupMarks):
    bets: Literal["all", "popular"] = Field(
        "all",
        description='"popular" ranks only points, rebounds, assists, threes and their '
        "combinations, which most sportsbooks offer.",
    )
    hide: str = Field(
        "",
        max_length=4000,
        pattern=rf"^({HIDDEN_BET}(,{HIDDEN_BET})*)?$",
        description="Player bets your sportsbook doesn't have, such as 12:steals,57:points. "
        "The next best ones take their place.",
    )

    @property
    def hidden_bets(self) -> set[tuple[int, str]]:
        pairs = (item.split(":") for item in self.hide.split(",") if item)
        return {(int(player_id), stat) for player_id, stat in pairs}


class CompareOddsParams(PageParams, DayParams):
    page_size: int = Field(100, ge=1, le=500)


class LineupParams(LineupMarks):
    match_id: int = Field(ge=1, le=MAX_ID)


class PicksParams(PageParams):
    status: Literal["pending", "finished"] | None = None


class StatLineParams(LineupParams):
    stat: Stat
    player_id: int = Field(ge=1, le=MAX_ID)
    line: float = Field(
        ge=0.5, le=100, multiple_of=0.5, description="Such as 24.5. Whole numbers can tie."
    )


class MatchupParams(NoParams):
    home_team_id: int = Field(ge=1, le=MAX_ID)
    away_team_id: int = Field(ge=1, le=MAX_ID)
    neutral_venue: bool = Field(False, description="True if neither team is at home.")


def find_team(session: Session, team_id: int) -> Team:
    team = queries.get_team(session, team_id) if 0 < team_id <= MAX_ID else None
    if team is None:
        raise HTTPException(status_code=404, detail=f"No team has the id {team_id}")
    return team


def season_or_latest(session: Session, season: int | None) -> int:
    chosen = season or queries.latest_season_with_results(session)
    if chosen is None:
        raise NoGamesError
    return chosen
