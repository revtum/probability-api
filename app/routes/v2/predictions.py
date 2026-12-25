"""v2 prediction endpoints."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.calculations.elo import Prediction
from app.database import queries
from app.errors import InvalidParameterError
from app.predictions.model_file import ModelReport
from app.predictions.service import CurrentModel
from app.presentation.common import present_season
from app.presentation.matches import present_checked_match
from app.presentation.predictions import present_matchup, present_model, present_performance
from app.providers.base import SCHEDULED
from app.routes.dependencies import Current, DatabaseSession, Report, Today
from app.routes.v2.lineups import predict_matches
from app.routes.v2.params import (
    CheckedParams,
    HistoryParams,
    MatchupParams,
    NoParams,
    UpcomingParams,
    find_team,
)
from app.schemas.v2.common import Item, ItemList
from app.schemas.v2.matches import CheckedMatch, PredictedMatch
from app.schemas.v2.predictions import Matchup, ModelInfo, Performance

router = APIRouter(prefix="/predictions", tags=["v2 predictions"])


@router.get(
    "/matchup",
    summary="Predict any matchup",
)
def get_matchup(
    session: DatabaseSession,
    report: Report,
    current: Current,
    params: Annotated[MatchupParams, Query()],
) -> Item[Matchup]:
    """Estimate who would win if two teams played now, even if no match is scheduled."""
    if params.home_team_id == params.away_team_id:
        raise InvalidParameterError("awayTeamId", "Choose two different teams")
    home = find_team(session, params.home_team_id)
    away = find_team(session, params.away_team_id)
    return Item(data=present_matchup(report, current, home, away, params.neutral_venue))


@router.get(
    "/model",
    summary="Get the model's test results",
)
def get_model(report: Report, _: Annotated[NoParams, Query()]) -> Item[ModelInfo]:
    """How the prediction model works and how well it did on seasons it hadn't seen."""
    return Item(data=present_model(report))


@router.get(
    "/upcoming",
    summary="Predict scheduled matches",
)
def list_upcoming(
    session: DatabaseSession,
    current: Current,
    today: Today,
    params: Annotated[UpcomingParams, Query()],
) -> ItemList[PredictedMatch]:
    """Scheduled matches with predictions, soonest first or strongest picks first. Marking
    players changes every match they're in, so also choose a day."""
    date_from = params.date_from or today
    if params.date_to and date_from > params.date_to:
        raise InvalidParameterError("dateTo", "dateTo must not be before dateFrom")
    _, games = queries.search_games(
        session,
        statuses={SCHEDULED},
        team_ids={params.team_id} if params.team_id else None,
        date_from=date_from,
        date_to=params.date_to,
        # A season has 1,230 games, so this is every scheduled game.
        limit=5000,
    )
    matches = predict_matches(session, games, current, params)
    if params.sort == "-confidence":
        matches.sort(key=lambda match: -match.prediction.confidence)
    page = matches[params.offset : params.offset + params.page_size]
    return ItemList(data=page, meta=params.meta(len(matches)))


@router.get(
    "/history",
    summary="Check past predictions",
)
def list_history(
    session: DatabaseSession,
    report: Report,
    current: Current,
    params: Annotated[HistoryParams, Query()],
) -> ItemList[CheckedMatch]:
    """Finished matches with the prediction made before each one, and whether it was right.

    Each prediction uses only games on earlier dates. Seasons used to choose the model's
    settings are left out, because their results would look better than they should.
    """
    predictions = [
        item
        for item in _checked_predictions(report, current, params)
        if max(item.probability, 1 - item.probability) >= params.min_confidence
        and (
            params.result is None
            or ((item.probability >= 0.5) == item.home_won) == (params.result == "correct")
        )
    ]
    # They start oldest first. Sorting by confidence keeps the newest first among equals.
    if params.sort != "startsAt":
        predictions.reverse()
    if params.sort.endswith("confidence"):
        predictions.sort(
            key=lambda item: max(item.probability, 1 - item.probability),
            reverse=params.sort == "-confidence",
        )
    page = predictions[params.offset : params.offset + params.page_size]
    games = queries.get_games(session, [item.game_id for item in page])
    return ItemList(
        data=[present_checked_match(game, item) for game, item in zip(games, page, strict=True)],
        meta=params.meta(len(predictions)),
    )


@router.get(
    "/performance",
    summary="Summarize past predictions",
)
def get_performance(
    report: Report, current: Current, params: Annotated[CheckedParams, Query()]
) -> Item[Performance]:
    """How often predictions were right, overall and by confidence.

    Covers the same matches as the history endpoint.
    """
    predictions = _checked_predictions(report, current, params)
    return Item(data=present_performance(predictions, _fair_seasons(report, current)))


def _fair_seasons(report: ModelReport, current: CurrentModel) -> list[int]:
    seasons = {game.season for game, _ in current.history}
    return sorted(season for season in seasons if season > max(report.tuning_seasons))


def _checked_predictions(
    report: ModelReport, current: CurrentModel, params: CheckedParams
) -> list[Prediction]:
    seasons = _fair_seasons(report, current)
    if params.season is not None and params.season not in seasons:
        labels = ", ".join(present_season(year).label for year in seasons) or "none yet"
        raise InvalidParameterError(
            "season", f"Predictions can only be checked fairly for: {labels}"
        )
    return [
        prediction
        for game, prediction in current.history
        if (game.season == params.season if params.season else game.season in seasons)
        and (params.team_id is None or params.team_id in (game.home_team_id, game.away_team_id))
    ]
