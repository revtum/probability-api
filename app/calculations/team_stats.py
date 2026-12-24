"""Team statistics from finished games. No web or database code in here."""

import datetime as dt
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from app.calculations.records import Record, calculate_record


@dataclass(frozen=True)
class GameResult:
    game_id: int
    date: dt.date
    home_team_id: int
    away_team_id: int
    home_score: int
    away_score: int


@dataclass(frozen=True)
class TeamGame:
    """One finished game, seen from one team's side."""

    game_id: int
    date: dt.date
    opponent_id: int
    is_home: bool
    own_score: int
    opponent_score: int

    @property
    def won(self) -> bool:
        return self.own_score > self.opponent_score


@dataclass(frozen=True)
class TeamStats:
    overall: Record
    home: Record
    away: Record
    last_ten: Record
    # None if no games were played.
    points_per_game: float | None
    points_allowed_per_game: float | None
    point_difference: float | None
    # 3 means three wins in a row, -3 three losses in a row.
    streak: int


def results_by_team(results: Iterable[GameResult]) -> dict[int, list[TeamGame]]:
    """Give each team its own list of games, keeping the order."""
    teams: dict[int, list[TeamGame]] = defaultdict(list)
    for game in results:
        home, away = game.home_team_id, game.away_team_id
        teams[home].append(
            TeamGame(game.game_id, game.date, away, True, game.home_score, game.away_score)
        )
        teams[away].append(
            TeamGame(game.game_id, game.date, home, False, game.away_score, game.home_score)
        )
    return dict(teams)


def summarize(games: list[TeamGame]) -> TeamStats:
    """Summarize one team's games, which must be oldest first."""
    count = len(games)
    scored = sum(game.own_score for game in games)
    allowed = sum(game.opponent_score for game in games)
    return TeamStats(
        overall=_record(games),
        home=_record([game for game in games if game.is_home]),
        away=_record([game for game in games if not game.is_home]),
        last_ten=_record(games[-10:]),
        points_per_game=scored / count if count else None,
        points_allowed_per_game=allowed / count if count else None,
        point_difference=(scored - allowed) / count if count else None,
        streak=_streak(games),
    )


def games_behind(leader: Record, team: Record) -> float:
    """The usual standings measure: half a game for each win and loss of difference."""
    return ((leader.wins - team.wins) + (team.losses - leader.losses)) / 2


def _record(games: list[TeamGame]) -> Record:
    return calculate_record([(game.own_score, game.opponent_score) for game in games])


def _streak(games: list[TeamGame]) -> int:
    length = 0
    for game in reversed(games):
        if game.won != games[-1].won:
            break
        length += 1
    return length if games and games[-1].won else -length
