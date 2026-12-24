"""Projects a player's stats, and the chance of going over a line.

A projection is the stat per minute times expected minutes, both leaning toward recent
games, then adjusted for the opponent, home court and missing teammates. The numbers below
were chosen on 2022-23 to 2024-25. Nothing here knows about the web or the database.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from app.calculations.lineups import GAME_MINUTES, PlayerLine

MINUTES_HALF_LIFE = 4
ROLE_HALF_LIFE = 8
OPPONENT_RATE = 0.05
LEAGUE_RATE = 0.002
# Chances need an average above 0.
SMALLEST_AVERAGE = 0.02

# Projections need this much evidence.
MIN_GAMES = 10
MIN_SEASON_GAMES = 5
MIN_USUAL_MINUTES = 12


class Stat(StrEnum):
    POINTS = "points"
    REBOUNDS = "rebounds"
    ASSISTS = "assists"
    THREES = "threes"
    STEALS = "steals"
    BLOCKS = "blocks"
    TURNOVERS = "turnovers"
    FIELD_GOALS = "fieldGoals"
    FREE_THROWS = "freeThrows"
    POINTS_REBOUNDS_ASSISTS = "pointsReboundsAssists"
    POINTS_REBOUNDS = "pointsRebounds"
    POINTS_ASSISTS = "pointsAssists"
    REBOUNDS_ASSISTS = "reboundsAssists"
    STEALS_BLOCKS = "stealsBlocks"


@dataclass(frozen=True)
class StatSettings:
    # A game this many games ago counts half as much.
    half_life: int
    # New players start at the league's average, worth this many minutes of evidence.
    starting_minutes: int
    # How strongly the opponent, home court and missing teammates count.
    opponent: float
    home: float
    teammates: float
    # The stat varies this many times more than pure chance would.
    spread: float


SETTINGS = {
    Stat.POINTS: StatSettings(12, 25, 1, 0.01, 0.25, 4),
    Stat.REBOUNDS: StatSettings(25, 25, 0.5, 0.01, 0.25, 1.4),
    Stat.ASSISTS: StatSettings(12, 25, 1, 0.02, 0.25, 1.3),
    Stat.THREES: StatSettings(25, 25, 0.5, 0.02, 0.25, 1.2),
    Stat.STEALS: StatSettings(50, 300, 0.5, 0, 0, 1.1),
    Stat.BLOCKS: StatSettings(25, 100, 1, 0.02, 0.25, 1.1),
    Stat.TURNOVERS: StatSettings(25, 100, 0.5, 0, 0.25, 1.1),
    Stat.FIELD_GOALS: StatSettings(12, 25, 1, 0, 0.25, 1.4),
    Stat.FREE_THROWS: StatSettings(12, 25, 0.5, 0.02, 0.25, 2.3),
    Stat.POINTS_REBOUNDS_ASSISTS: StatSettings(12, 25, 1, 0.01, 0.25, 4),
    Stat.POINTS_REBOUNDS: StatSettings(12, 25, 1, 0.01, 0.25, 4),
    Stat.POINTS_ASSISTS: StatSettings(12, 25, 1, 0.01, 0.25, 4),
    Stat.REBOUNDS_ASSISTS: StatSettings(12, 25, 1, 0.01, 0.25, 1.8),
    Stat.STEALS_BLOCKS: StatSettings(25, 100, 1, 0.01, 0, 1.2),
}


def stat_values(box_score: Mapping[str, int]) -> dict[Stat, int]:
    """Every stat for one game, from the columns of the player_games table."""
    points = box_score["points"]
    rebounds = box_score["offensive_rebounds"] + box_score["defensive_rebounds"]
    assists = box_score["assists"]
    steals, blocks = box_score["steals"], box_score["blocks"]
    shots, free_throws = box_score["field_goals_made"], box_score["free_throws_made"]
    return {
        Stat.POINTS: points,
        Stat.REBOUNDS: rebounds,
        Stat.ASSISTS: assists,
        # Every made shot is worth 2, and a three is worth 1 more.
        Stat.THREES: points - 2 * shots - free_throws,
        Stat.STEALS: steals,
        Stat.BLOCKS: blocks,
        Stat.TURNOVERS: box_score["turnovers"],
        Stat.FIELD_GOALS: shots,
        Stat.FREE_THROWS: free_throws,
        Stat.POINTS_REBOUNDS_ASSISTS: points + rebounds + assists,
        Stat.POINTS_REBOUNDS: points + rebounds,
        Stat.POINTS_ASSISTS: points + assists,
        Stat.REBOUNDS_ASSISTS: rebounds + assists,
        Stat.STEALS_BLOCKS: steals + blocks,
    }


@dataclass(frozen=True)
class Projection:
    value: float
    season_average: float
    # Games this season.
    games_played: int


@dataclass(frozen=True)
class LineChances:
    over: float
    under: float
    # Exactly the line, which is only possible with whole numbers. Bets are then refunded.
    tie: float


class _Average:
    """An average where recent games count more."""

    def __init__(self, half_life: int) -> None:
        self.keep = 0.5 ** (1 / half_life)
        self.total = 0.0
        self.weight = 0.0

    def add(self, amount: float, weight: float = 1) -> None:
        self.total = self.total * self.keep + amount
        self.weight = self.weight * self.keep + weight

    @property
    def value(self) -> float:
        return self.total / self.weight


class _PlayerHistory:
    def __init__(self) -> None:
        self.stats = {stat: _Average(item.half_life) for stat, item in SETTINGS.items()}
        self.minutes = _Average(MINUTES_HALF_LIFE)
        self.role = _Average(ROLE_HALF_LIFE)
        self.games = 0
        self.season = 0
        self.season_games = 0
        self.season_totals = dict.fromkeys(SETTINGS, 0)

    def add(self, season: int, line: PlayerLine) -> None:
        if season != self.season:
            self.season, self.season_games = season, 0
            self.season_totals = dict.fromkeys(SETTINGS, 0)
        self.minutes.add(line.minutes)
        self.role.add(line.minutes)
        self.games += 1
        self.season_games += 1
        for stat, value in line.stats.items():
            self.stats[stat].add(value, line.minutes)
            self.season_totals[stat] += value


class StatsModel:
    """Goes through games in date order. Project first, then learn from the game."""

    def __init__(self) -> None:
        self._players: dict[int, _PlayerHistory] = {}
        self._season = 0
        self._last_players: dict[int, list[int]] = {}
        # What opponents usually total against each team, and against any team.
        self._allowed: dict[int, dict[Stat, float]] = {}
        self._usual_total: dict[Stat, float] | None = None
        self._league_totals = dict.fromkeys(SETTINGS, 0)
        self._league_minutes = 0

    def begin_season(self, season: int) -> None:
        if season != self._season:
            self._season = season
            self._last_players.clear()

    def project(
        self, player_id: int, team_id: int, opponent_id: int, is_home: bool
    ) -> dict[Stat, Projection]:
        """Projections if the player plays. Empty if there's too little history."""
        player = self._players.get(player_id)
        if (
            player is None
            or player.season != self._season
            or player.games < MIN_GAMES
            or player.season_games < MIN_SEASON_GAMES
            or player.role.value < MIN_USUAL_MINUTES
        ):
            return {}
        open_minutes = self._open_minutes(team_id)
        projections = {}
        for stat, settings in SETTINGS.items():
            history = player.stats[stat]
            start = self._league_totals[stat] / self._league_minutes
            rate = (history.total + settings.starting_minutes * start) / (
                history.weight + settings.starting_minutes
            )
            value = (
                rate
                * player.minutes.value
                * self._opponent_effect(opponent_id, stat) ** settings.opponent
                * (1 + settings.home if is_home else 1 - settings.home)
                * open_minutes**settings.teammates
            )
            projections[stat] = Projection(
                value, player.season_totals[stat] / player.season_games, player.season_games
            )
        return projections

    def learn(
        self,
        season: int,
        home_id: int,
        home_players: list[PlayerLine],
        away_id: int,
        away_players: list[PlayerLine],
    ) -> None:
        self.begin_season(season)
        for team_id, opponent_id, lines in (
            (home_id, away_id, home_players),
            (away_id, home_id, away_players),
        ):
            self._learn_opponent(
                opponent_id,
                {stat: sum(line.stats[stat] for line in lines) for stat in SETTINGS},
            )
            for line in lines:
                self._players.setdefault(line.player_id, _PlayerHistory()).add(season, line)
                self._league_minutes += line.minutes
                for stat, value in line.stats.items():
                    self._league_totals[stat] += value
            self._last_players[team_id] = [line.player_id for line in lines]

    def _learn_opponent(self, opponent_id: int, totals: dict[Stat, int]) -> None:
        if self._usual_total is None:
            self._usual_total = dict(totals)
        usual = self._usual_total
        allowed = self._allowed.setdefault(opponent_id, dict(usual))
        for stat, total in totals.items():
            allowed[stat] += OPPONENT_RATE * (total - allowed[stat])
            usual[stat] += LEAGUE_RATE * (total - usual[stat])

    def _opponent_effect(self, opponent_id: int, stat: Stat) -> float:
        """More than 1 if teams usually get more of this stat against the opponent."""
        allowed = self._allowed.get(opponent_id)
        if allowed is None or not self._usual_total[stat]:
            return 1
        return allowed[stat] / self._usual_total[stat]

    def _open_minutes(self, team_id: int) -> float:
        """More than 1 if the players from the last game usually play fewer minutes."""
        players = self._last_players.get(team_id, [])
        total = sum(self._players[player].minutes.value for player in players)
        if total <= 100:
            return 1
        return min(1.35, max(0.85, GAME_MINUTES / total))


def line_chances(stat: Stat, projection: float, line: float) -> LineChances:
    """The chance of finishing over, under or exactly on a line."""
    at_most = _chance_at_most(stat, projection, math.floor(line))
    if line != math.floor(line):
        return LineChances(over=1 - at_most, under=at_most, tie=0)
    below = _chance_at_most(stat, projection, int(line) - 1)
    return LineChances(over=1 - at_most, under=below, tie=at_most - below)


def likely_range(stat: Stat, projection: float) -> tuple[int, int]:
    """Where a player lands at least 8 times out of 10."""
    low = 0
    while _chance_at_most(stat, projection, low) < 0.1:
        low += 1
    high = low
    while _chance_at_most(stat, projection, high) < 0.9:
        high += 1
    return low, high


def starting_line(season_average: float) -> float:
    """The half just above a player's average, so it can't end in a tie."""
    return math.floor(season_average) + 0.5


def _chance_at_most(stat: Stat, projection: float, count: int) -> float:
    """Uses the negative binomial distribution, which suits counts that vary a lot."""
    spread = SETTINGS[stat].spread
    shape = max(projection, SMALLEST_AVERAGE) / (spread - 1)
    chance = spread**-shape
    total = 0.0
    for number in range(count + 1):
        total += chance
        chance *= (number + shape) / (number + 1) * (spread - 1) / spread
    return min(total, 1.0)
