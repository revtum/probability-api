"""v2 responses about how many points a player will score."""

import datetime as dt
from typing import Literal

from pydantic import Field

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


class PointsRange(ApiModel):
    low: int
    high: int


class PlayerPoints(ApiModel):
    """One player's points in one match, assuming they play."""

    player: PlayerRef
    match: MatchRef
    team: TeamRef
    opponent: TeamRef
    is_home: bool
    projected_points: float
    season_average: float
    season_games: int = Field(description="Sample size: the player's games this season.")
    line: float = Field(
        description="Just above the player's season average. It isn't a bookmaker's line."
    )
    pick: Side = Field(description="The more likely side of the line.")
    confidence: float = Field(description="The picked side's chance, 0.5 to 1.")
    over_probability: float
    under_probability: float


class UpcomingPlayerPoints(PlayerPoints):
    is_questionable: bool = Field(description="On the injury report, but may play.")
    likely_range: PointsRange = Field(
        description="Where the points land about 8 times out of 10."
    )
    recent_points: list[int] = Field(description="Last 5 games, newest first.")


class CheckedPlayerPoints(PlayerPoints):
    actual_points: int
    was_correct: bool


class PointsLine(ApiModel):
    """The chances for a line you choose."""

    line: float
    pick: Side
    over_probability: float
    under_probability: float
    tie_probability: float = Field(
        description="Exactly the line. 0 for lines ending in .5, which can't tie."
    )
    projected_points: float


class PointsPerformance(ApiModel):
    available_seasons: list[Season] = Field(
        description="Seasons that weren't used to choose the settings."
    )
    predictions_tested: int = Field(description="Sample size: one per player per game.")
    correct: int
    accuracy: float | None = Field(
        description="How often the pick was right, using a line at the season average."
    )
    average_miss: float | None = Field(
        description="How many points projections were off by, on average."
    )
    season_average_miss: float | None = Field(
        description="The same if you just use the season average, for comparison."
    )
    by_confidence: list[ConfidenceGroup]
