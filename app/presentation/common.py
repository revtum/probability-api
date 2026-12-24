"""Turns our stored values into the ones frontends see.

Nothing in this folder reads the database or knows about web requests. Each function
takes data that was already fetched and returns a v2 schema.
"""

from app.calculations import records
from app.database.models import Team
from app.providers.base import FINAL, SCHEDULED, SeasonType
from app.schemas.v2.common import (
    Competition,
    MatchStatus,
    Record,
    Season,
    Stage,
    Streak,
    TeamRef,
    WinsLosses,
)

# Everything loaded so far is NBA. A second sport would need its own entry, chosen by
# something stored with each game.
SPORT = "basketball"
COMPETITION = Competition(id="nba", name="NBA")

STATUSES = {
    SCHEDULED: MatchStatus.SCHEDULED,
    "delayed": MatchStatus.SCHEDULED,
    "in_progress": MatchStatus.LIVE,
    FINAL: MatchStatus.FINISHED,
    "postponed": MatchStatus.POSTPONED,
    "suspended": MatchStatus.POSTPONED,
    "canceled": MatchStatus.CANCELED,
    "abandoned": MatchStatus.CANCELED,
}
STAGES = {
    SeasonType.REGULAR: Stage.REGULAR_SEASON,
    SeasonType.CUP: Stage.CUP,
    SeasonType.PLAYIN: Stage.PLAY_IN,
    SeasonType.PLAYOFFS: Stage.PLAYOFFS,
}


def present_status(stored: str) -> MatchStatus:
    return STATUSES.get(stored, MatchStatus.UNKNOWN)


def stored_statuses(status: MatchStatus) -> set[str]:
    """The reverse of present_status, for filtering."""
    return {stored for stored, shown in STATUSES.items() if shown == status}


def stored_season_type(stage: Stage) -> SeasonType:
    return next(stored for stored, shown in STAGES.items() if shown == stage)


def present_season(year: int) -> Season:
    return Season(year=year, label=f"{year}-{(year + 1) % 100:02}")


def team_ref(team: Team) -> TeamRef:
    return TeamRef(
        id=team.id,
        name=team.full_name,
        short_name=team.name,
        abbreviation=team.abbreviation,
    )


def present_record(record: records.Record) -> Record:
    return Record(
        wins=record.wins,
        losses=record.losses,
        games_played=record.games_played,
        win_rate=rounded(record.win_percentage, 4),
    )


def wins_losses(record: records.Record) -> WinsLosses:
    return WinsLosses(wins=record.wins, losses=record.losses)


def present_streak(streak: int) -> Streak | None:
    if streak == 0:
        return None
    return Streak(result="win" if streak > 0 else "loss", length=abs(streak))


def rounded(value: float | None, places: int = 1) -> float | None:
    return None if value is None else round(value, places)
