"""v2 responses about how much of a stat a player will get."""

import datetime as dt
from typing import Literal

from pydantic import Field

from app.calculations.player_stats import Stat
from app.schemas.v2.common import ApiModel, Season, TeamRef, UtcTime
from app.schemas.v2.predictions import ConfidenceGroup

Side = Literal["over", "under"]


class PlayerRef(ApiModel):
    id: int
    name: str


class MatchRef(ApiModel):
    id: int
    game_date: dt.date
    starts_at: UtcTime | None


class StatRange(ApiModel):
    low: int
    high: int


class PlayerStat(ApiModel):
    """One stat for one player in one match, assuming they play."""

    stat: Stat
    player: PlayerRef
    match: MatchRef
    team: TeamRef
    opponent: TeamRef
    is_home: bool
    projection: float = Field(description="The expected average.")
    season_average: float
    season_games: int = Field(description="Sample size: the player's games this season.")
    line: float = Field(
        description="Just above the player's season average. It isn't a bookmaker's line."
    )
    pick: Side = Field(description="The more likely side of the line.")
    confidence: float = Field(description="The picked side's chance, 0.5 to 1.")
    over_probability: float
    under_probability: float


class UpcomingPlayerStat(PlayerStat):
    is_questionable: bool = Field(description="On the injury report, but may play.")
    likely_range: StatRange = Field(
        description="Where the player lands at least 8 times out of 10."
    )
    recent_games: list[int] = Field(description="The stat in the last 10 games, newest first.")


class CheckedPlayerStat(PlayerStat):
    actual: int
    was_correct: bool


class StatLine(ApiModel):
    """The chances for a line you choose."""

    stat: Stat
    line: float
    pick: Side
    over_probability: float
    under_probability: float
    tie_probability: float = Field(
        description="Exactly the line. 0 for lines ending in .5, which can't tie."
    )
    projection: float


class StatPerformance(ApiModel):
    stat: Stat
    predictions_tested: int = Field(description="Sample size: one per player per game.")
    correct: int
    accuracy: float = Field(
        description="How often the pick was right, using a line at the season average."
    )
    simple_accuracy: float = Field(
        description="How often you'd be right by always choosing the same side, whichever "
        "was right more often. Compare accuracy with this."
    )
    average_miss: float = Field(description="How far off projections were, on average.")
    season_average_miss: float = Field(
        description="The same if you just use the season average, for comparison."
    )
    by_confidence: list[ConfidenceGroup]


class StatsPerformance(ApiModel):
    available_seasons: list[Season] = Field(
        description="Seasons that weren't used to choose the settings."
    )
    stats: list[StatPerformance]
