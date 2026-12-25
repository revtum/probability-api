"""v2 response for a game's picks when you say who plays."""

import datetime as dt
from typing import Literal

from pydantic import Field

from app.schemas.v2.best_bets import BestPlayerBet
from app.schemas.v2.common import ApiModel, TeamRef
from app.schemas.v2.matches import PredictedMatch
from app.schemas.v2.player_stats import PlayerRef


class LineupPlayer(ApiModel):
    player: PlayerRef
    team: TeamRef
    usual_minutes: float
    status: Literal["playing", "questionable", "out"]
    miss_probability: float = Field(
        description="From the injury report and recent absences, or 0 or 1 if you said."
    )


class RosterPlayer(LineupPlayer):
    match_id: int


class DayRoster(ApiModel):
    game_date: dt.date
    players: list[RosterPlayer] = Field(
        description="Regulars in games that haven't started, most minutes first."
    )


class LineupPick(BestPlayerBet):
    projection_before: float = Field(description="The projection without your changes.")
    is_strong: bool = Field(description="Meets the same rules as the day's best picks.")


class GameLineup(ApiModel):
    match: PredictedMatch = Field(description="Its win chances include your changes.")
    home_win_probability_before: float = Field(
        description="The home team's chance without your changes."
    )
    roster: list[LineupPlayer] = Field(
        description="Both teams' regulars, most minutes first."
    )
    picks: list[LineupPick]
