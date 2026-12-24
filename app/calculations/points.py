"""Projects how many points a player will score, and the chance of going over a line.

A projection is points per minute times expected minutes, both leaning toward recent
games, then adjusted for the opponent, home court and missing teammates. The numbers below
were chosen on 2022-23 to 2024-25. Nothing here knows about the web or the database.
"""

import math
from dataclasses import dataclass

from app.calculations.lineups import GAME_MINUTES, PlayerLine

# A game this many games ago counts half as much.
SCORING_HALF_LIFE = 12
MINUTES_HALF_LIFE = 4
ROLE_HALF_LIFE = 8
# New players start at the league's average scoring, worth this many minutes of evidence.
STARTING_MINUTES = 25
OPPONENT_RATE = 0.05
HOME_EFFECT = 0.01
# How strongly players score more when the team's usual minutes aren't filled.
MISSING_TEAMMATES_EFFECT = 0.25
STARTING_TEAM_SCORE = 112.0
# Scores vary this many times more than pure chance would.
SPREAD = 4

# Projections need this much evidence.
MIN_GAMES = 10
MIN_SEASON_GAMES = 5
MIN_USUAL_MINUTES = 12


@dataclass(frozen=True)
class Projection:
    points: float
    season_average: float
    # Games this season.
    games_played: int


@dataclass(frozen=True)
class LineChances:
    over: float
    under: float
    # Exactly the line, which is only possible with whole numbers. Bets are then refunded.
    tie: float


@dataclass
class _Average:
    """An average where recent games count more."""

    half_life: int
    total: float = 0
    weight: float = 0

    def add(self, amount: float, weight: float = 1) -> None:
        keep = 0.5 ** (1 / self.half_life)
        self.total = self.total * keep + amount
        self.weight = self.weight * keep + weight

    @property
    def value(self) -> float:
        return self.total / self.weight


class _PlayerHistory:
    def __init__(self) -> None:
        self.scoring = _Average(SCORING_HALF_LIFE)
        self.minutes = _Average(MINUTES_HALF_LIFE)
        self.role = _Average(ROLE_HALF_LIFE)
        self.games = 0
        self.season = 0
        self.season_games = 0
        self.season_points = 0

    def add(self, season: int, line: PlayerLine) -> None:
        if season != self.season:
            self.season, self.season_games, self.season_points = season, 0, 0
        self.scoring.add(line.points, line.minutes)
        self.minutes.add(line.minutes)
        self.role.add(line.minutes)
        self.games += 1
        self.season_games += 1
        self.season_points += line.points


class PointsModel:
    """Goes through games in date order. Project first, then learn from the game."""

    def __init__(self) -> None:
        self._players: dict[int, _PlayerHistory] = {}
        self._season = 0
        self._last_players: dict[int, list[int]] = {}
        self._points_allowed: dict[int, float] = {}
        self._team_score = STARTING_TEAM_SCORE
        self._league_points = self._league_minutes = 1e-9

    def begin_season(self, season: int) -> None:
        if season != self._season:
            self._season = season
            self._last_players.clear()

    def project(
        self, player_id: int, team_id: int, opponent_id: int, is_home: bool
    ) -> Projection | None:
        """The projection if the player plays, or None if there's too little history."""
        player = self._players.get(player_id)
        if (
            player is None
            or player.season != self._season
            or player.games < MIN_GAMES
            or player.season_games < MIN_SEASON_GAMES
            or player.role.value < MIN_USUAL_MINUTES
        ):
            return None
        league_rate = self._league_points / self._league_minutes
        rate = (player.scoring.total + STARTING_MINUTES * league_rate) / (
            player.scoring.weight + STARTING_MINUTES
        )
        opponent = self._points_allowed.get(opponent_id, self._team_score) / self._team_score
        home = 1 + HOME_EFFECT if is_home else 1 - HOME_EFFECT
        points = (
            rate * player.minutes.value * opponent * home * self._teammates_effect(team_id)
        )
        return Projection(
            points, player.season_points / player.season_games, player.season_games
        )

    def learn(
        self,
        season: int,
        home_id: int,
        home_players: list[PlayerLine],
        home_score: int,
        away_id: int,
        away_players: list[PlayerLine],
        away_score: int,
    ) -> None:
        self.begin_season(season)
        for team_id, opponent_id, lines, score in (
            (home_id, away_id, home_players, home_score),
            (away_id, home_id, away_players, away_score),
        ):
            allowed = self._points_allowed.get(opponent_id, self._team_score)
            self._points_allowed[opponent_id] = allowed + OPPONENT_RATE * (score - allowed)
            self._team_score += 0.002 * (score - self._team_score)
            for line in lines:
                history = self._players.setdefault(line.player_id, _PlayerHistory())
                history.add(season, line)
                self._league_points += line.points
                self._league_minutes += line.minutes
            self._last_players[team_id] = [line.player_id for line in lines]

    def _teammates_effect(self, team_id: int) -> float:
        """More than 1 if the players from the last game usually play fewer minutes."""
        players = self._last_players.get(team_id, [])
        total = sum(self._players[player].minutes.value for player in players)
        if total <= 100:
            return 1
        return min(1.35, max(0.85, GAME_MINUTES / total)) ** MISSING_TEAMMATES_EFFECT


def line_chances(projected_points: float, line: float) -> LineChances:
    """The chance of scoring over, under or exactly a line."""
    at_most = _chance_at_most(projected_points, math.floor(line))
    if line != math.floor(line):
        return LineChances(over=1 - at_most, under=at_most, tie=0)
    below = _chance_at_most(projected_points, int(line) - 1)
    return LineChances(over=1 - at_most, under=below, tie=at_most - below)


def likely_range(projected_points: float) -> tuple[int, int]:
    """The points a player lands between about 8 times out of 10."""
    low = 0
    while _chance_at_most(projected_points, low) < 0.1:
        low += 1
    high = low
    while _chance_at_most(projected_points, high) < 0.9:
        high += 1
    return low, high


def starting_line(season_average: float) -> float:
    """The half point just above a player's average, so it can't end in a tie."""
    return math.floor(season_average) + 0.5


def _chance_at_most(projected_points: float, points: int) -> float:
    """Uses the negative binomial distribution, which suits counts that vary a lot."""
    average = max(projected_points, 0.5)
    shape = average / (SPREAD - 1)
    chance = SPREAD**-shape
    total = 0.0
    for number in range(points + 1):
        total += chance
        chance *= (number + shape) / (number + 1) * (SPREAD - 1) / SPREAD
    return min(total, 1.0)
