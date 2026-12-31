"""Builds up-to-date ratings from the database."""

import datetime as dt
from collections import Counter
from dataclasses import dataclass, field, replace
from threading import Lock
from weakref import WeakKeyDictionary

from sqlalchemy.orm import Session

from app.calculations.elo import EloModel, EloSettings, FinishedGame, Prediction, replay
from app.database.models import Absence
from app.database.queries import (
    latest_finished_date,
    lineup_edges,
    list_absences,
    list_finished_games,
    model_data_version,
    next_lineup_changes,
)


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
    # How much injuries and lineup changes favour the home team in each game.
    lineup_edges: dict[int, float] = field(default_factory=dict)
    # The same for one team, as of its next game.
    lineup_changes: dict[int, float] = field(default_factory=dict)
    absences: dict[int, list[tuple[Absence, str]]] = field(default_factory=dict)

    def matchup_edge(self, home_id: int, away_id: int) -> float:
        """The lineup edge if these teams played now."""
        return self.lineup_changes.get(home_id, 0) - self.lineup_changes.get(away_id, 0)


# The newest model for each database, with the data version and settings it was built from.
_remembered: WeakKeyDictionary[object, tuple[tuple, CurrentModel]] = WeakKeyDictionary()
_lock = Lock()


def get_current_model(session: Session, settings: EloSettings) -> CurrentModel:
    """The up-to-date model, built again only when new data has been loaded.

    Requests run at the same time, so the lock makes them wait for one build instead of
    each doing their own.
    """
    database = session.get_bind()
    # Read before building. If data is loaded meanwhile, the next request sees a newer
    # version and builds again.
    version = (model_data_version(session), settings)
    with _lock:
        found = _remembered.get(database)
        if found is None or found[0] != version:
            found = (version, build_current_model(session, settings))
            _remembered[database] = found
    current = found[1]
    # Predicting a game in a new season changes the ratings, so each caller gets a copy.
    return replace(current, model=current.model.copy())


def build_current_model(session: Session, settings: EloSettings) -> CurrentModel:
    """Replay every finished game, which takes about 0.2 seconds."""
    edges = lineup_edges(session)
    games = list_finished_games(session, edges)
    data_through = latest_finished_date(session)
    if not games or data_through is None:
        raise NoGamesError
    model, predictions = replay(games, settings)
    games_by_team = Counter(
        team_id for game in games for team_id in (game.home_team_id, game.away_team_id)
    )
    history = list(zip(games, predictions, strict=True))
    absences = list_absences(session)
    # Detach them, because the model outlives this session.
    for rows in absences.values():
        for absence, _ in rows:
            session.expunge(absence)
    return CurrentModel(
        model,
        len(games),
        games_by_team,
        data_through,
        history,
        lineup_edges={game_id: before for game_id, (before, _) in edges.items()},
        lineup_changes=next_lineup_changes(session),
        absences=absences,
    )
