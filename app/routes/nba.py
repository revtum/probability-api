"""NBA endpoints. They read from our database and never call the provider."""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.calculations.records import calculate_record
from app.database import queries
from app.database.connection import get_session
from app.providers.base import SeasonType
from app.schemas.nba import (
    GameResponse,
    GamesResponse,
    RecordResponse,
    TeamResponse,
    TeamSummary,
)

router = APIRouter(prefix="/v1/nba", tags=["nba"])

# FastAPI opens a database session for each request that asks for one.
DatabaseSession = Annotated[Session, Depends(get_session)]
Season = Annotated[
    int, Query(ge=1946, le=2100, description="Year the season started: 2024 means 2024-25.")
]


@router.get("/teams")
def get_teams(session: DatabaseSession) -> list[TeamResponse]:
    """List every team in the loaded games."""
    return [TeamResponse.model_validate(team) for team in queries.list_teams(session)]


@router.get("/games")
def get_games(
    session: DatabaseSession,
    season: Season | None = None,
    season_type: SeasonType | None = None,
    date: dt.date | None = None,
    team_id: Annotated[int | None, Query(ge=1, le=2_147_483_647)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> GamesResponse:
    """List games in date order. Combine filters to narrow the results."""
    total, games = queries.list_games(
        session,
        season=season,
        season_type=season_type,
        date=date,
        team_id=team_id,
        limit=limit,
        offset=offset,
    )
    return GamesResponse(
        total=total, games=[GameResponse.model_validate(game) for game in games]
    )


@router.get("/teams/{team_id}/record")
def get_team_record(
    session: DatabaseSession,
    team_id: int,
    season: Season,
    season_type: SeasonType = SeasonType.REGULAR,
) -> RecordResponse:
    """A team's wins and losses in one season, from finished games only."""
    # Larger numbers don't fit the database's ID column, so no team can have them.
    team = queries.get_team(session, team_id) if 0 < team_id <= 2_147_483_647 else None
    if team is None:
        raise HTTPException(status_code=404, detail="No team has this id")
    record = calculate_record(
        queries.list_team_scores(session, team_id, season, season_type)
    )
    percentage = record.win_percentage
    return RecordResponse(
        team=TeamSummary.model_validate(team),
        season=season,
        season_type=season_type,
        wins=record.wins,
        losses=record.losses,
        games_played=record.games_played,
        win_percentage=None if percentage is None else round(percentage, 4),
    )
