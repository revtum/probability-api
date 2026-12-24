"""Builds up-to-date ratings from the database."""

import datetime as dt
from collections import Counter
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.calculations.elo import EloModel, EloSettings, FinishedGame, Prediction, replay
from app.database.queries import latest_finished_date, list_finished_games


class NoGamesError(Exception):
    """There is nothing to learn from yet."""


@dataclass(frozen=True)
class CurrentModel:
    model: EloModel
    games_used: int
    games_by_team: Counter[int]
    data_through: dt.date
    # Every finished game with the prediction made just before it, oldest first.
    history: list[tuple[FinishedGame, Prediction]]


def build_current_model(session: Session, settings: EloSettings) -> CurrentModel:
    """Replay every finished game. This takes well under a second for a few seasons,
    so ratings are always current and never need to be stored."""
    games = list_finished_games(session)
    data_through = latest_finished_date(session)
    if not games or data_through is None:
        raise NoGamesError
    model, predictions = replay(games, settings)
    games_by_team = Counter(
        team_id for game in games for team_id in (game.home_team_id, game.away_team_id)
    )
    history = list(zip(games, predictions, strict=True))
    return CurrentModel(model, len(games), games_by_team, data_through, history)
