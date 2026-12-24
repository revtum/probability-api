"""v2 team responses: list, profile, standings and analytics."""

from pydantic import Field

from app.schemas.v2.common import (
    ApiModel,
    Competition,
    Record,
    Season,
    Stage,
    Streak,
    TeamRef,
    WinsLosses,
)
from app.schemas.v2.matches import FormGame, MatchSummary


class TeamOverview(TeamRef):
    city: str
    conference: str | None
    division: str | None


class Scoring(ApiModel):
    points_per_game: float | None
    points_allowed_per_game: float | None
    average_point_difference: float | None


class TeamProfile(TeamOverview):
    sport: str
    competition: Competition
    season: Season = Field(description="The season the statistics below are for.")
    record: Record = Field(description="Regular season only, like all statistics here.")
    home_record: Record
    away_record: Record
    scoring: Scoring
    streak: Streak | None
    current_rating: float = Field(
        description="Strength after the latest loaded result, whichever season you asked for."
    )
    recent_form: list[FormGame] = Field(
        description="Last 5 games of the season, playoffs included, newest first."
    )
    next_match: MatchSummary | None


class StandingRow(ApiModel):
    rank: int
    team: TeamRef
    wins: int
    losses: int
    win_rate: float
    games_behind: float
    last_ten: WinsLosses
    streak: Streak
    average_point_difference: float


class ConferenceStandings(ApiModel):
    name: str | None
    teams: list[StandingRow]


class Standings(ApiModel):
    season: Season
    conferences: list[ConferenceStandings]


class LeagueSummary(ApiModel):
    games_played: int
    points_per_team_per_game: float | None
    home_win_rate: float | None


class TeamAnalytics(ApiModel):
    team: TeamRef
    conference: str | None
    record: Record
    points_per_game: float
    points_allowed_per_game: float
    average_point_difference: float
    home_win_rate: float | None
    away_win_rate: float | None
    last_ten: WinsLosses
    streak: Streak
    current_rating: float


class AnalyticsReport(ApiModel):
    season: Season
    stage: Stage
    league: LeagueSummary
    teams: list[TeamAnalytics]
