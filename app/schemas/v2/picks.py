"""v2 requests and responses for tracking your own picks."""

from typing import Literal, Self

from pydantic import ConfigDict, Field, field_validator, model_validator

from app.calculations.pick_tracker import PickResult
from app.calculations.player_stats import Stat
from app.schemas.v2.common import ApiModel, TeamRef, UtcTime
from app.schemas.v2.player_stats import MatchRef, PlayerRef

MAX_ID = 2_147_483_647


class NewPick(ApiModel):
    """A pick on who wins needs only matchId and side. A player pick needs them all."""

    model_config = ConfigDict(extra="forbid")

    match_id: int = Field(ge=1, le=MAX_ID)
    side: Literal["home", "away", "over", "under"]
    player_id: int | None = Field(None, ge=1, le=MAX_ID)
    stat: Stat | None = None
    line: float | None = Field(
        None, ge=0.5, le=100, multiple_of=0.5, description="The sportsbook's line."
    )
    american_odds: int | None = Field(
        None, ge=-100_000, le=100_000, description="Such as -110 or 150. Needed for profit."
    )
    out: list[int] = Field([], max_length=40, description="Players you know are out.")
    playing: list[int] = Field([], max_length=40, description="Players you know are playing.")

    @field_validator("american_odds")
    @classmethod
    def check_odds(cls, value: int | None) -> int | None:
        if value is not None and abs(value) < 100:
            raise ValueError("American odds are never between -100 and 100")
        return value

    @model_validator(mode="after")
    def check_parts(self) -> Self:
        parts = (self.player_id, self.stat, self.line)
        if self.side in ("over", "under") and None in parts:
            raise ValueError("over and under need playerId, stat and line")
        if self.side in ("home", "away") and parts != (None, None, None):
            raise ValueError("home and away can't have playerId, stat or line")
        return self


class SavedPick(ApiModel):
    id: int
    saved_at: UtcTime
    match: MatchRef
    player: PlayerRef | None = Field(description="Null for a pick on who wins.")
    team: TeamRef = Field(description="The player's team, or the team picked to win.")
    opponent: TeamRef
    is_home: bool
    stat: Stat | None
    pick: Literal["win", "over", "under"]
    line: float | None
    american_odds: int | None
    chance: float = Field(description="The model's chance when you saved it.")
    result: PickResult = Field(
        description="push: exactly on the line. void: the player didn't play."
    )
    actual: int | None = Field(description="What the player really got.")
    profit_per_100: float | None = Field(
        description="From a bet of 100. Null without odds, or until the game is finished."
    )


class PickSummary(ApiModel):
    """How your picks did. Pushes and voids don't count as right or wrong."""

    saved: int
    pending: int
    correct: int
    wrong: int
    accuracy: float | None
    accuracy_low: float | None = Field(
        description="With so few or many picks, the true rate is probably between these two."
    )
    accuracy_high: float | None
    expected_accuracy: float | None = Field(
        description="The model's average chance for the same picks."
    )
    picks_with_odds: int = Field(description="Finished picks that have odds.")
    break_even_accuracy: float | None = Field(
        description="How often picks at your odds must be right to not lose money."
    )
    accuracy_with_odds: float | None = Field(
        description="Compare this with breakEvenAccuracy, as it covers the same picks."
    )
    profit_per_100: float | None = Field(
        description="Average profit per pick from betting 100 on each."
    )

