"""The API version made for frontends. All v2 endpoints are collected here."""

from fastapi import APIRouter

from app.routes.v2 import best_bets, home, matches, picks, player_stats, predictions, teams
from app.schemas.v2.common import ErrorResponse

router = APIRouter(
    prefix="/v2",
    responses={
        404: {"model": ErrorResponse, "description": "Not found"},
        422: {"model": ErrorResponse, "description": "Invalid parameter"},
        503: {"model": ErrorResponse, "description": "Database unavailable or empty"},
    },
)
for module in (home, matches, teams, predictions, player_stats, best_bets, picks):
    router.include_router(module.router)
