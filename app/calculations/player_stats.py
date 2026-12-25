"""The player stats that can be predicted, and the chance of going over a line.

app/calculations/player_model.py makes the projections. The settings are in
player_model.json, learned from 2021-22 to 2024-25. Nothing here knows about the web or the database.
"""

import json
import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path

SETTINGS_PATH = Path(__file__).with_name("player_model.json")
# Chances need an average above 0.
SMALLEST_AVERAGE = 0.02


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
    # How much a stat varies compared with pure chance: 1 + base * projection ** power.
    spread_base: float
    spread_power: float
    # Below 1 pulls chances toward 50%, because the model tends to be a little too sure.
    trust: float
    # The projection's logarithm is start plus every weight times its fact.
    start: float
    weights: dict[str, float]


def _load_settings() -> dict[Stat, StatSettings]:
    raw = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    return {Stat(stat): StatSettings(**values) for stat, values in raw.items()}


def save_settings(settings: dict[Stat, StatSettings]) -> None:
    raw = {stat.value: asdict(item) for stat, item in settings.items()}
    text = json.dumps(raw, indent=1) + "\n"
    SETTINGS_PATH.write_text(text, encoding="utf-8", newline="\n")


SETTINGS = _load_settings()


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
class LineChances:
    over: float
    under: float
    # Exactly the line, which is only possible with whole numbers. Bets are then refunded.
    tie: float


def line_chances(stat: Stat, projection: float, line: float) -> LineChances:
    """The chance of finishing over, under or exactly on a line."""
    over = _chance_above(stat, projection, math.floor(line))
    if line != math.floor(line):
        return LineChances(over=over, under=1 - over, tie=0)
    at_least = _chance_above(stat, projection, int(line) - 1)
    return LineChances(over=over, under=1 - at_least, tie=at_least - over)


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


def _chance_above(stat: Stat, projection: float, count: int) -> float:
    if count < 0:
        return 1.0
    chance = min(max(1 - _chance_at_most(stat, projection, count), 1e-9), 1 - 1e-9)
    odds = (chance / (1 - chance)) ** SETTINGS[stat].trust
    return odds / (1 + odds)


def _spread(stat: Stat, projection: float) -> float:
    settings = SETTINGS[stat]
    return 1 + settings.spread_base * max(projection, SMALLEST_AVERAGE) ** settings.spread_power


def _chance_at_most(stat: Stat, projection: float, count: int) -> float:
    """Uses the negative binomial distribution, which suits counts that vary a lot."""
    spread = _spread(stat, projection)
    shape = max(projection, SMALLEST_AVERAGE) / (spread - 1)
    chance = spread**-shape
    total = 0.0
    for number in range(count + 1):
        total += chance
        chance *= (number + shape) / (number + 1) * (spread - 1) / spread
    return min(total, 1.0)
