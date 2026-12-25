"""Presents games as matches."""

from typing import Any

from app.calculations import elo
from app.database.models import Game, Team
from app.predictions.model_file import ModelReport
from app.predictions.service import CurrentModel
from app.presentation.common import (
    COMPETITION,
    SPORT,
    STAGES,
    present_season,
    present_status,
    team_ref,
)
from app.presentation.predictions import (
    present_basis,
    present_checked_prediction,
    present_prediction,
)
from app.providers.base import FINAL, SeasonType
from app.schemas.v2.matches import (
    CheckedMatch,
    FormGame,
    HeadToHead,
    MatchAbsences,
    MatchDetail,
    MatchForm,
    MatchSummary,
    MatchTeam,
    PlayerAbsence,
    PredictedMatch,
)


def present_match(game: Game) -> MatchSummary:
    return MatchSummary(**_summary_values(game))


def present_predicted_match(
    game: Game, current: CurrentModel, edge_change: float = 0
) -> PredictedMatch:
    """edge_change is how much the user's own lineup news favours the home team."""
    return PredictedMatch(
        **_summary_values(game),
        prediction=_prediction(game, current, edge_change),
        absences=_absences(game, current),
    )


def present_checked_match(game: Game, prediction: elo.Prediction) -> CheckedMatch:
    return CheckedMatch(
        **_summary_values(game), prediction=present_checked_prediction(prediction)
    )


def present_match_detail(
    game: Game,
    home_games: list[Game],
    away_games: list[Game],
    meetings: list[Game],
    report: ModelReport,
    current: CurrentModel | None,
) -> MatchDetail:
    """home_games, away_games and meetings are earlier finished games, newest first."""
    home_wins = sum(_winner_id(meeting) == game.home_team_id for meeting in meetings)
    return MatchDetail(
        **_summary_values(game),
        form=MatchForm(
            home=[present_form_game(item, game.home_team_id) for item in home_games],
            away=[present_form_game(item, game.away_team_id) for item in away_games],
        ),
        head_to_head=HeadToHead(
            games_played=len(meetings),
            home_wins=home_wins,
            away_wins=len(meetings) - home_wins,
            recent_matches=[present_match(meeting) for meeting in meetings[:5]],
        ),
        prediction=_prediction(game, current) if current else None,
        prediction_basis=present_basis(report, current) if current else None,
        absences=_absences(game, current) if current else None,
    )


def present_form_game(game: Game, team_id: int) -> FormGame:
    is_home = game.home_team_id == team_id
    scores = (game.home_score, game.away_score)
    own, opponent = scores if is_home else scores[::-1]
    return FormGame(
        match_id=game.id,
        game_date=game.date,
        opponent=team_ref(game.away_team if is_home else game.home_team),
        is_home=is_home,
        team_score=own,
        opponent_score=opponent,
        result="win" if own > opponent else "loss",
    )


def _summary_values(game: Game) -> dict[str, Any]:
    winner = None
    if game.status == FINAL:
        winner = "home" if game.home_score > game.away_score else "away"
    return {
        "id": game.id,
        "sport": SPORT,
        "competition": COMPETITION,
        "season": present_season(game.season),
        "stage": STAGES[SeasonType(game.season_type)],
        "status": present_status(game.status),
        "game_date": game.date,
        "starts_at": game.start_time,
        "home": _match_team(game.home_team, game.home_score),
        "away": _match_team(game.away_team, game.away_score),
        "winner": winner,
    }


def _match_team(team: Team, score: int | None) -> MatchTeam:
    return MatchTeam(**team_ref(team).model_dump(), score=score)


def _prediction(game: Game, current: CurrentModel, edge_change: float = 0):
    # Ratings move toward average when a new season starts.
    current.model.begin_season(game.season)
    return present_prediction(
        current,
        game.home_team_id,
        game.away_team_id,
        game.season_type == SeasonType.CUP,
        current.lineup_edges.get(game.id, 0) + edge_change,
    )


def _absences(game: Game, current: CurrentModel) -> MatchAbsences:
    def side(team_id: int) -> list[PlayerAbsence]:
        return [
            PlayerAbsence(
                player_name=name,
                status=absence.status,
                reason=absence.reason,
                usual_minutes=absence.usual_minutes,
                report_date=absence.report_date,
            )
            for absence, name in current.absences.get(game.id, [])
            if absence.team_id == team_id
        ]

    return MatchAbsences(home=side(game.home_team_id), away=side(game.away_team_id))


def _winner_id(game: Game) -> int:
    return game.home_team_id if game.home_score > game.away_score else game.away_team_id
