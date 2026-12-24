"""The shape of the JSON that comes out of the NBA endpoints."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field

from app.providers.base import SeasonType


class TeamSummary(BaseModel):
    # from_attributes lets Pydantic copy values straight from a database row.
    model_config = ConfigDict(from_attributes=True)

    id: int
    abbreviation: str
    full_name: str


class TeamResponse(TeamSummary):
    city: str
    name: str
    conference: str | None
    division: str | None


class GameResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    season: int = Field(description="Year the season started: 2024 means 2024-25.")
    season_type: SeasonType
    date: dt.date
    start_time: dt.datetime | None
    status: str
    home_team: TeamSummary
    away_team: TeamSummary
    home_score: int | None = Field(description="Empty until the game is final.")
    away_score: int | None = Field(description="Empty until the game is final.")


class GamesResponse(BaseModel):
    total: int = Field(description="How many games match, across all pages.")
    games: list[GameResponse]


class RecordResponse(BaseModel):
    team: TeamSummary
    season: int
    season_type: SeasonType
    wins: int
    losses: int
    games_played: int = Field(description="The sample size: finished games counted.")
    win_percentage: float | None = Field(
        description="From 0 to 1. Empty if no games were played."
    )
