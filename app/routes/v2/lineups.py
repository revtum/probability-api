"""Predicts matches using what the user knows about who plays."""

from sqlalchemy.orm import Session

from app.database import queries
from app.database.models import Game
from app.predictions.service import CurrentModel
from app.presentation.lineup import win_edge_change
from app.presentation.matches import present_predicted_match
from app.routes.v2.params import LineupMarks
from app.schemas.v2.matches import PredictedMatch


def predict_matches(
    session: Session, games: list[Game], current: CurrentModel, marks: LineupMarks
) -> list[PredictedMatch]:
    out, playing = marks.out_ids, marks.playing_ids
    roster = []
    if out or playing:
        roster = queries.list_lineup_players(session, {game.id for game in games})
    return [
        present_predicted_match(game, current, win_edge_change(game, roster, out, playing))
        for game in games
    ]
