"""Rates players from their stats, and measures how much stronger or weaker a team's
lineup is than usual.

Each player's rating is their impact per minute. A lineup's quality is the average rating
of the players available, counting regular starters more. The change from the team's usual
quality is what matters, because the team's Elo rating already covers its normal strength.

The numbers below were chosen on 2022-23 to 2024-25. Nothing here knows about the web or
the database.
"""

import datetime as dt
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

# A game this many games ago counts half as much toward a player's rating.
HALF_LIFE_GAMES = 200
# New players start near a below-average rating worth this many minutes of evidence.
STARTING_MINUTES = 300
BELOW_AVERAGE = 0.08
# How quickly a team's usual quality follows its recent lineups.
USUAL_QUALITY_RATE = 0.01
PLUS_MINUS_WEIGHT = 0.3
GAME_MINUTES = 240
PLAYERS_COUNTED = 11
# When players are missing, the others play more, but at most this much more.
MOST_EXTRA_MINUTES = 1.35
# Someone who hasn't played for this many team games isn't expected to play, unless they
# were on the injury report and have now left it.
RECENT_GAMES = 10


@dataclass(frozen=True)
class PlayerLine:
    """One player's game."""

    player_id: int
    minutes: float
    impact: float
    # Every stat for the game, if projections need them.
    stats: Mapping[str, int] = field(default_factory=dict)
    # Attempted.
    shots: int = 0
    free_throws: int = 0


@dataclass(frozen=True)
class LineupGame:
    game_id: int
    season: int
    date: dt.date
    home_team_id: int
    away_team_id: int
    # None if the game hasn't been played, or its player stats are missing.
    home_players: list[PlayerLine] | None
    away_players: list[PlayerLine] | None
    # The home score minus the away score.
    margin: int = 0
    is_playoffs: bool = False


@dataclass(frozen=True)
class LineupChange:
    """Quality compared with the team's usual. Negative is weaker, None is not known."""

    # Using only what was known before the game.
    home_before: float | None
    away_before: float | None
    # Using who really played.
    home_played: float | None
    away_played: float | None
    # Who was expected to play before the game.
    home_expected: tuple[int, ...] = ()
    away_expected: tuple[int, ...] = ()


def impact(
    *,
    points: int,
    field_goals_made: int,
    field_goals_attempted: int,
    free_throws_made: int,
    free_throws_attempted: int,
    offensive_rebounds: int,
    defensive_rebounds: int,
    assists: int,
    steals: int,
    blocks: int,
    turnovers: int,
    fouls: int,
    plus_minus: int,
) -> float:
    """Sum up a player's game in one number. Based on John Hollinger's Game Score, plus
    part of the score difference while they were on court."""
    return (
        points
        - 0.7 * (field_goals_attempted - field_goals_made)
        - 0.3 * field_goals_made
        - 0.4 * (free_throws_attempted - free_throws_made)
        + 0.7 * offensive_rebounds
        + 0.3 * defensive_rebounds
        + steals
        + 0.7 * assists
        + 0.7 * blocks
        - 0.4 * fouls
        - turnovers
        + PLUS_MINUS_WEIGHT * plus_minus
    )


def lineup_quality(players: Iterable[tuple[float, float]]) -> float | None:
    """The average rating over a whole game, from each player's usual minutes and rating.
    None if too little is known."""
    counted = sorted(players, reverse=True)[:PLAYERS_COUNTED]
    total = sum(minutes for minutes, _ in counted)
    if total < GAME_MINUTES / 4:
        return None
    scale = min(MOST_EXTRA_MINUTES, GAME_MINUTES / total)
    covered = min(GAME_MINUTES, scale * total)
    known = sum(minutes * rating for minutes, rating in counted) / total * covered
    # Minutes nobody covers go to unknown, below-average players.
    return (known - (GAME_MINUTES - covered) * BELOW_AVERAGE) / 48


class PlayerRatings:
    """Every player's rating and usual minutes, updated after each game."""

    _keep = 0.5 ** (1 / HALF_LIFE_GAMES)

    def __init__(self) -> None:
        self._impact: dict[int, float] = defaultdict(float)
        self._minutes: dict[int, float] = defaultdict(float)
        self._games: dict[int, float] = defaultdict(float)
        self._league_impact = self._league_minutes = 1e-9

    def usual_minutes(self, player_id: int) -> float:
        games = self._games.get(player_id)
        return self._minutes[player_id] / games if games else 0

    def rating(self, player_id: int) -> float:
        """Impact per minute, compared with the league average."""
        average = self._league_impact / self._league_minutes
        impact_sum = self._impact.get(player_id, 0) + STARTING_MINUTES * (average - BELOW_AVERAGE)
        minutes = self._minutes.get(player_id, 0) + STARTING_MINUTES
        return impact_sum / minutes - average

    def lineup_quality(self, player_ids: Iterable[int]) -> float | None:
        """The average rating over a whole game, or None if too little is known."""
        return lineup_quality((self.usual_minutes(item), self.rating(item)) for item in player_ids)

    def learn(self, players: list[PlayerLine]) -> None:
        for line in players:
            for totals, amount in (
                (self._impact, line.impact),
                (self._minutes, line.minutes),
                (self._games, 1),
            ):
                totals[line.player_id] = totals[line.player_id] * self._keep + amount
            self._league_impact = self._league_impact * 0.9999 + line.impact
            self._league_minutes = self._league_minutes * 0.9999 + line.minutes


class LineupTracker:
    """Goes through games in date order, remembering who plays for each team."""

    def __init__(self) -> None:
        self.ratings = PlayerRatings()
        self.team_of: dict[int, int] = {}
        self._season: int | None = None
        self._last_players: dict[int, list[int]] = {}
        self._last_seen: dict[int, int] = {}
        self._games_played: dict[int, int] = defaultdict(int)
        self._were_out: set[int] = set()
        self._usual_quality: dict[int, float] = {}

    def begin_season(self, season: int) -> None:
        """Forget who plays where, because teams change over the summer."""
        if season != self._season:
            self._season = season
            for memory in (
                self.team_of,
                self._last_players,
                self._last_seen,
                self._games_played,
                self._were_out,
            ):
                memory.clear()

    def expected_players(self, team_id: int, out: set[int] | None) -> list[int]:
        """Who should play. out is the injury report, if there is one."""
        if out is None:
            return self._last_players.get(team_id, [])
        roster = [player for player, team in self.team_of.items() if team == team_id]
        expected = [
            player
            for player in roster
            if player not in out
            and (
                self._games_played[team_id] - self._last_seen[player] < RECENT_GAMES
                or player in self._were_out
            )
        ]
        self._were_out.update(player for player in roster if player in out)
        return expected

    def change(self, team_id: int, player_ids: list[int]) -> float | None:
        """How these players compare with the team's usual lineup."""
        usual = self._usual_quality.get(team_id)
        quality = self.ratings.lineup_quality(player_ids)
        return None if usual is None or quality is None else quality - usual

    def learn(self, team_id: int, players: list[PlayerLine]) -> None:
        player_ids = [line.player_id for line in players]
        quality = self.ratings.lineup_quality(player_ids)
        if quality is not None:
            usual = self._usual_quality.get(team_id, quality)
            self._usual_quality[team_id] = usual + USUAL_QUALITY_RATE * (quality - usual)
        self.ratings.learn(players)
        self._games_played[team_id] += 1
        for player_id in player_ids:
            self.team_of[player_id] = team_id
            self._last_seen[player_id] = self._games_played[team_id]
            self._were_out.discard(player_id)
        self._last_players[team_id] = player_ids


def lineup_changes(
    games: Iterable[LineupGame],
    reports: dict[dt.date, set[int]],
    tracker: LineupTracker | None = None,
) -> dict[int, LineupChange]:
    """Work out every game's lineup changes. The games must be in date order.

    reports gives the players listed as out on a date. Dates without a report use the
    players from each team's last game instead.
    """
    tracker = tracker or LineupTracker()
    result = {}
    for game in games:
        tracker.begin_season(game.season)
        out = reports.get(game.date)
        sides = (
            (game.home_team_id, game.home_players),
            (game.away_team_id, game.away_players),
        )
        expected = [tracker.expected_players(team_id, out) for team_id, _ in sides]
        before = [
            tracker.change(team_id, players)
            for (team_id, _), players in zip(sides, expected, strict=True)
        ]
        played = [
            None
            if players is None
            else tracker.change(team_id, [line.player_id for line in players])
            for team_id, players in sides
        ]
        result[game.game_id] = LineupChange(*before, *played, *map(tuple, expected))
        for team_id, players in sides:
            if players is not None:
                tracker.learn(team_id, players)
    return result
