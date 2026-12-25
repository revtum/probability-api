"""v2 responses about the most useful picks for a day."""

import datetime as dt
from typing import Literal

from pydantic import Field

from app.calculations.player_stats import Stat
from app.schemas.v2.common import ApiModel, TeamRef, UtcTime
from app.schemas.v2.matches import PredictedMatch
from app.schemas.v2.player_stats import MatchRef, PlayerRef, UpcomingPlayerStat


class BestPlayerBet(UpcomingPlayerStat):
    average_alone_probability: float = Field(
        description="The same pick's chance if all you knew was the season average. The "
        "list puts the biggest differences first."
    )


class ValueBet(ApiModel):
    """A bet at the best sportsbook price found."""

    match: MatchRef
    player: PlayerRef | None = Field(description="Null for bets on who wins.")
    team: TeamRef
    opponent: TeamRef
    is_home: bool
    stat: Stat | None
    pick: Literal["win", "over", "under"]
    line: float | None
    american_odds: int
    bookmaker: str
    updated_at: UtcTime = Field(description="When the sportsbook last changed the odds.")
    chance: float = Field(description="The model's chance of winning the bet.")
    tie_probability: float = Field(description="Exactly the line, so the stake is returned.")
    market_chance: float | None = Field(
        description="The sportsbooks' own chance, averaged, without their margin. If the "
        "model is far above it, the sportsbooks may know something it doesn't."
    )
    value_per_100: float = Field(
        description="Average profit from betting 100, if the model's chance is right."
    )
    cautious_value_per_100: float = Field(
        description="The same after taking the cushion off the model's chance."
    )
    market_value_per_100: float | None = Field(
        description="The same using the sportsbooks' average chance instead of the model's. "
        "Above 0 means this site pays more than the others think it should. Null with "
        "fewer than 3 sportsbooks."
    )
    verdict: Literal["strong", "consider", "close", "skip"] = Field(
        description='"consider" if it stays profitable after the cushion, and "strong" if '
        'the other sportsbooks\' prices agree. "close" only pays without the cushion.'
    )


class SiteOdds(ApiModel):
    """American odds at one sportsbook. Null for sides that don't apply or aren't offered."""

    bookmaker: str
    line: float | None
    over_odds: int | None
    under_odds: int | None
    home_odds: int | None
    away_odds: int | None


class OddsComparison(ApiModel):
    bet: ValueBet = Field(description="The best side, line and site, even if it's a skip.")
    sites: list[SiteOdds]


class PickRecord(ApiModel):
    picks: int = Field(description="Sample size.")
    correct: int
    accuracy: float | None
    average_confidence: float | None = Field(description="What the model expected.")


class BestBets(ApiModel):
    game_date: dt.date | None = Field(description="Null if no games are coming up.")
    available_dates: list[dt.date] = Field(description="The next 7 days with games.")
    data_updated_at: UtcTime | None = Field(description="When games were last loaded.")
    injury_report_date: dt.date | None = Field(
        description="Old injury news makes picks worse, so update if this isn't today."
    )
    odds_loaded_at: UtcTime | None = Field(
        description="Null if no sportsbook odds are loaded for this day."
    )
    cushion: float = Field(
        description="Taken off the model's chance before calling a bet worth considering."
    )
    value_bets: list[ValueBet] = Field(
        description="At most 10 bets the model expects to profit from, best first. Only "
        "covers the bets that odds were loaded for."
    )
    winners: list[PredictedMatch] = Field(
        description="Teams with at least a 60% chance, most likely first."
    )
    players: list[BestPlayerBet] = Field(description="At most 10, one per player.")
    player_record: PickRecord = Field(
        description="How past days' player lists did, with the season average as the line."
    )
