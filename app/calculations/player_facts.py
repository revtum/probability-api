"""Collects what is known about a player before a game: recent stats and minutes, rest, the
opponent, and which teammates are missing.

Go through games in date order: ask for facts first, then learn from the game. Nothing here
knows about the web or the database.
"""

import datetime as dt
import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from app.calculations.lineups import GAME_MINUTES, RECENT_GAMES, LineupGame, PlayerLine
from app.calculations.player_stats import Stat

# A game this many games ago counts half as much. Several speeds are kept, and the model
# decides how much each one matters.
STAT_HALF_LIVES = (3, 8, 20, 60)
MINUTES_HALF_LIVES = (2, 5, 15)
STEADY = 2

# Projections need this much evidence.
MIN_GAMES = 10
MIN_SEASON_GAMES = 5
MIN_USUAL_MINUTES = 12

# How often a regular misses the next game after missing this many in a row. Measured on
# 2021-22 to 2024-25, and used when there's no injury report to go by.
MISS_CHANCES = (0.101, 0.517, 0.668, 0.73, 0.789, 0.822, 0.856, 0.865, 0.913, 0.902)
QUESTIONABLE_CHANCE = 0.5
OUT = "out"

HOME_POINTS = 2.3
STATS = tuple(Stat)
# The stats, then shots and free throws attempted.
COLUMNS = len(STATS) + 2
SHOTS, FREE_THROWS = len(STATS), len(STATS) + 1


class Facts(NamedTuple):
    """Each field is one number, or one number per column in COLUMNS."""

    is_home: float
    back_to_back: float
    opponent_back_to_back: float
    rest_days: float
    expected_margin: float
    is_playoffs: float
    season_games: float
    games_missed: float
    days_since_played: float
    last_minutes: float
    season_minutes: float
    minutes_swing: float
    roster_minutes: float
    # The share of the team's minutes that is missing, now and in the player's usual games.
    missing_minutes: float
    usual_missing_minutes: float
    minutes: np.ndarray
    # Per minute, one row for each half-life.
    rates: np.ndarray
    season_average: np.ndarray
    league_rate: np.ndarray
    # What teams get against this opponent compared with usual, slow and quick to change.
    opponent_slow: np.ndarray
    opponent_fast: np.ndarray
    # The share of the team's stats that is missing.
    missing_share: np.ndarray
    usual_missing_share: np.ndarray


@dataclass(frozen=True)
class Share:
    """What a player usually brings, as a share of the team's total."""

    minutes: float
    stats: np.ndarray


class _Average:
    __slots__ = ("keep", "total", "weight")

    def __init__(self, half_life: float) -> None:
        self.keep = 0.5 ** (1 / half_life)
        self.total: float | np.ndarray = 0.0
        self.weight = 0.0

    def add(self, amount, weight: float = 1) -> None:
        self.total = self.total * self.keep + amount
        self.weight = self.weight * self.keep + weight

    @property
    def value(self):
        return self.total / self.weight


class _Player:
    def __init__(self, missing: Share) -> None:
        self.stats = [_Average(half_life) for half_life in STAT_HALF_LIVES]
        self.minutes = [_Average(half_life) for half_life in MINUTES_HALF_LIVES]
        self.minutes_squared = _Average(MINUTES_HALF_LIVES[STEADY])
        self.role = _Average(8)
        self.usual_missing_minutes = missing.minutes
        self.usual_missing_share = missing.stats
        self.games = self.season = self.season_games = 0
        self.season_minutes = self.last_minutes = 0.0
        self.season_totals = np.zeros(COLUMNS)
        self.last_date = dt.date.min

    @property
    def usual_minutes(self) -> float:
        return self.minutes[STEADY].value

    def rates(self, league_rate: np.ndarray, minutes: float) -> np.ndarray:
        """New players start at the league's average, worth this many minutes."""
        return np.array(
            [(item.total + minutes * league_rate) / (item.weight + minutes) for item in self.stats]
        )

    def add(self, season: int, date: dt.date, line: PlayerLine, missing: Share) -> None:
        if season != self.season:
            self.season, self.season_games, self.season_minutes = season, 0, 0.0
            self.season_totals = np.zeros(COLUMNS)
        values = _values(line)
        for average in self.stats:
            average.add(values, line.minutes)
        for average in self.minutes:
            average.add(line.minutes)
        self.minutes_squared.add(line.minutes**2)
        self.role.add(line.minutes)
        self.games += 1
        self.season_games += 1
        self.season_minutes += line.minutes
        self.season_totals = self.season_totals + values
        self.last_minutes = line.minutes
        self.last_date = date
        self.usual_missing_minutes += 0.12 * (missing.minutes - self.usual_missing_minutes)
        self.usual_missing_share = self.usual_missing_share + 0.12 * (
            missing.stats - self.usual_missing_share
        )


class FactsTracker:
    def __init__(self) -> None:
        self._players: dict[int, _Player] = {}
        self._season = 0
        self._team_of: dict[int, int] = {}
        self._games_played: dict[int, int] = defaultdict(int)
        self._last_seen: dict[int, int] = {}
        self._last_date: dict[int, dt.date] = {}
        # How many points better than average each team is.
        self._strength: dict[int, float] = defaultdict(float)
        self._team_total = np.zeros(COLUMNS)
        self._allowed_slow: dict[int, np.ndarray] = {}
        self._allowed_fast: dict[int, np.ndarray] = {}
        self._league_total = np.zeros(COLUMNS)
        self._league_minutes = 1e-9

    def begin_season(self, season: int) -> None:
        """Forget who plays where, because teams change over the summer."""
        if season == self._season:
            return
        self._season = season
        for memory in (self._team_of, self._games_played, self._last_seen, self._last_date):
            memory.clear()
        for team_id in self._strength:
            self._strength[team_id] *= 0.6

    def roster(self, team_id: int) -> list[int]:
        """Everyone who played in the team's last few games."""
        played = self._games_played[team_id]
        return [
            player_id
            for player_id, team in self._team_of.items()
            if team == team_id and played - self._last_seen[player_id] < RECENT_GAMES
        ]

    def shares(self, team_id: int) -> dict[int, Share]:
        """What each of the team's regulars usually brings."""
        league_rate = self._league_total / self._league_minutes
        team_total = np.maximum(self._team_total, 1e-3)
        result = {}
        for player_id in self.roster(team_id):
            player = self._players[player_id]
            minutes = player.usual_minutes
            if minutes >= MIN_USUAL_MINUTES:
                average = player.stats[STEADY]
                rate = (average.total + 50 * league_rate) / (average.weight + 50)
                result[player_id] = Share(minutes / GAME_MINUTES, minutes * rate / team_total)
        return result

    def usual_minutes(self, player_id: int) -> float:
        return self._players[player_id].usual_minutes

    def miss_chance(self, player_id: int, statuses: Mapping[int, str] | None) -> float:
        """How likely a regular is to miss the next game. statuses is the injury report."""
        status = statuses.get(player_id) if statuses is not None else None
        if status is not None:
            return 1.0 if status == OUT else QUESTIONABLE_CHANCE
        missed = self._games_played[self._team_of[player_id]] - self._last_seen[player_id]
        if statuses is not None and missed == 0:
            return 0.0
        return MISS_CHANCES[min(missed, len(MISS_CHANCES) - 1)]

    def facts(
        self,
        game: LineupGame,
        team_id: int,
        player_ids: Iterable[int],
        miss_chances: Mapping[int, float],
    ) -> dict[int, Facts]:
        """Facts for each player with enough history, if they play."""
        is_home = team_id == game.home_team_id
        opponent_id = game.away_team_id if is_home else game.home_team_id
        shares = self.shares(team_id)
        missing = _add_shares(shares, miss_chances)
        league_rate = self._league_total / self._league_minutes
        team_total = np.maximum(self._team_total, 1e-3)
        rest = self._rest(team_id, game.date)
        opponent_rest = self._rest(opponent_id, game.date)
        margin = self._strength[team_id] - self._strength[opponent_id]
        roster_minutes = (
            sum(self._players[player].minutes[1].value for player in self.roster(team_id))
            or GAME_MINUTES
        )
        result = {}
        for player_id in player_ids:
            player = self._players.get(player_id)
            if (
                player is None
                or player.season != self._season
                or player.games < MIN_GAMES
                or player.season_games < MIN_SEASON_GAMES
                or player.role.value < MIN_USUAL_MINUTES
            ):
                continue
            # The projection is for when this player plays, whatever the report says.
            now = missing
            if miss_chances.get(player_id):
                now = _add_shares(shares, {**miss_chances, player_id: 0})
            usual = player.usual_minutes
            stayed = self._team_of.get(player_id) == team_id
            result[player_id] = Facts(
                is_home=is_home,
                back_to_back=rest == 1,
                opponent_back_to_back=opponent_rest == 1,
                rest_days=rest,
                expected_margin=margin + (HOME_POINTS if is_home else -HOME_POINTS),
                is_playoffs=game.is_playoffs,
                season_games=player.season_games,
                games_missed=(
                    min(self._games_played[team_id] - self._last_seen[player_id], 15)
                    if stayed
                    else 0
                ),
                days_since_played=min((game.date - player.last_date).days, 30),
                last_minutes=player.last_minutes,
                season_minutes=player.season_minutes / player.season_games,
                minutes_swing=math.sqrt(max(player.minutes_squared.value - usual**2, 0)),
                roster_minutes=roster_minutes,
                missing_minutes=now.minutes,
                usual_missing_minutes=player.usual_missing_minutes,
                minutes=np.array([average.value for average in player.minutes]),
                rates=player.rates(league_rate, 25),
                season_average=player.season_totals / player.season_games,
                league_rate=league_rate,
                opponent_slow=self._allowed_slow.get(opponent_id, team_total) / team_total,
                opponent_fast=self._allowed_fast.get(opponent_id, team_total) / team_total,
                missing_share=now.stats,
                usual_missing_share=player.usual_missing_share,
            )
        return result

    def missing_from(self, team_id: int, lines: list[PlayerLine]) -> dict[int, float]:
        """The regulars who turned out not to play."""
        played = {line.player_id for line in lines}
        return {player: 1.0 for player in self.shares(team_id) if player not in played}

    def skip(self, game: LineupGame) -> None:
        """Remember that a scheduled game comes before later ones, for counting rest."""
        for team_id in (game.home_team_id, game.away_team_id):
            for player_id in self.roster(team_id):
                if self._games_played[team_id] == self._last_seen[player_id]:
                    self._players[player_id].last_date = game.date
            self._last_date[team_id] = game.date

    def learn(self, game: LineupGame) -> None:
        self.begin_season(game.season)
        sides = (
            (game.home_team_id, game.away_team_id, game.home_players),
            (game.away_team_id, game.home_team_id, game.away_players),
        )
        missing = {
            team_id: _add_shares(self.shares(team_id), self.missing_from(team_id, lines))
            for team_id, _, lines in sides
        }
        for team_id, opponent_id, lines in sides:
            total = sum(_values(line) for line in lines)
            if not self._team_total.any():
                self._team_total = total.astype(float)
            for allowed, rate in ((self._allowed_slow, 0.05), (self._allowed_fast, 0.12)):
                before = allowed.get(opponent_id, self._team_total)
                allowed[opponent_id] = before + rate * (total - before)
            self._team_total = self._team_total + 0.002 * (total - self._team_total)
            self._games_played[team_id] += 1
            self._last_date[team_id] = game.date
            for line in lines:
                player = self._players.get(line.player_id)
                if player is None:
                    player = self._players[line.player_id] = _Player(missing[team_id])
                player.add(game.season, game.date, line, missing[team_id])
                self._team_of[line.player_id] = team_id
                self._last_seen[line.player_id] = self._games_played[team_id]
                self._league_total = self._league_total + _values(line)
                self._league_minutes += line.minutes
        home, away = game.home_team_id, game.away_team_id
        surprise = game.margin - HOME_POINTS - (self._strength[home] - self._strength[away])
        self._strength[home] += 0.05 * surprise
        self._strength[away] -= 0.05 * surprise

    def _rest(self, team_id: int, date: dt.date) -> int:
        last = self._last_date.get(team_id)
        return 5 if last is None else min((date - last).days, 5)


def _values(line: PlayerLine) -> np.ndarray:
    return np.array(
        [*(line.stats[stat] for stat in STATS), line.shots, line.free_throws], dtype=float
    )


def _add_shares(shares: Mapping[int, Share], chances: Mapping[int, float]) -> Share:
    minutes, stats = 0.0, np.zeros(COLUMNS)
    for player_id, chance in chances.items():
        share = shares.get(player_id)
        if share is not None and chance:
            minutes += chance * share.minutes
            stats += chance * share.stats
    return Share(minutes, stats)
