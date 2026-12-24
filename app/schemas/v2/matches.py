"""v2 match responses: a compact summary for lists, and a detailed match page."""

import datetime as dt
from typing import Literal

from pydantic import Field

from app.schemas.v2.common import (
    ApiModel,
    Competition,
    MatchStatus,
    Season,
    Stage,
    TeamRef,
    UtcTime,
)
from app.schemas.v2.predictions import Basis, CheckedPrediction, Prediction


class MatchTeam(TeamRef):
    score: int | None = Field(description="Null until the match is finished.")


class MatchSummary(ApiModel):
    id: int
    sport: str
    competition: Competition
    season: Season
    stage: Stage
    status: MatchStatus
    game_date: dt.date = Field(
        description="The match day where the league plays (US Eastern for the NBA). "
        "Group a schedule by this."
    )
    starts_at: UtcTime | None = Field(
        description="Exact start in UTC. Convert it to the viewer's time zone. "
        "Null if not known."
    )
    home: MatchTeam
    away: MatchTeam
    winner: Literal["home", "away"] | None = Field(
        description="Null until the match is finished."
    )


class PlayerAbsence(ApiModel):
    player_name: str
    status: Literal["out", "questionable"] = Field(
        description="The prediction expects questionable players to play."
    )
    reason: str | None = Field(description="Such as the injured body part.")
    usual_minutes: float = Field(description="Average minutes when they play.")
    report_date: dt.date = Field(description="The morning of the injury report.")


class MatchAbsences(ApiModel):
    """Injured and suspended players, most-used first. Only for matches in the next 14
    days, and empty if nobody is listed or no report is loaded."""

    home: list[PlayerAbsence]
    away: list[PlayerAbsence]


class PredictedMatch(MatchSummary):
    prediction: Prediction
    absences: MatchAbsences


class CheckedMatch(MatchSummary):
    prediction: CheckedPrediction


class FormGame(ApiModel):
    """One recent game, seen from one team's side."""

    match_id: int
    game_date: dt.date
    opponent: TeamRef
    is_home: bool
    team_score: int
    opponent_score: int
    result: Literal["win", "loss"]


class MatchForm(ApiModel):
    home: list[FormGame]
    away: list[FormGame]


class HeadToHead(ApiModel):
    """Earlier meetings in the loaded seasons. Wins are for today's home and away teams,
    wherever those games were played."""

    games_played: int
    home_wins: int
    away_wins: int
    recent_matches: list[MatchSummary] = Field(description="Up to 5, newest first.")


class MatchDetail(MatchSummary):
    form: MatchForm = Field(
        description="Each team's last 5 games before this match, newest first."
    )
    head_to_head: HeadToHead
    prediction: Prediction | None = Field(description="Only for scheduled matches.")
    prediction_basis: Basis | None
    absences: MatchAbsences | None = Field(description="Only for scheduled matches.")
