"""Chooses each day's most useful player picks.

Ranking by chance alone would fill the list with picks anyone could make, such as a guard
getting under 0.5 blocks. Picks are ranked by how much more likely they are than the
player's season average alone suggests. This was chosen on 2022-23 to 2024-25.
"""

import datetime as dt
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from statistics import mean

from app.calculations.odds import OddsFormat, remove_margin, to_decimal
from app.calculations.player_stats import Stat, line_chances

PICKS_PER_DAY = 10
MIN_CHANCE = 0.6
MIN_SEASON_GAMES = 10
# Sportsbooks mostly offer lines for regular scorers.
MIN_POINTS_AVERAGE = 10
# Past best bets won a little less often than expected, and sportsbooks know things the
# model doesn't. So a bet has to stay profitable with this much taken off its chance.
CUSHION = 0.05


@dataclass(frozen=True)
class Candidate:
    date: dt.date
    player_id: int
    stat: str
    season_average: float
    line: float
    over_probability: float
    season_games: int
    points_average: float


def rank_best_bets(candidates: Iterable[Candidate]) -> dict[int, int]:
    """Return {position in candidates: rank that day}, with 1 the best. Each player has at
    most one pick a day, because one player's stats rise and fall together."""
    by_day = defaultdict(list)
    for position, item in enumerate(candidates):
        chance = max(item.over_probability, 1 - item.over_probability)
        if (
            chance >= MIN_CHANCE
            and item.season_games >= MIN_SEASON_GAMES
            and item.points_average >= MIN_POINTS_AVERAGE
        ):
            alone = average_alone(
                item.stat, item.season_average, item.line, item.over_probability >= 0.5
            )
            by_day[item.date].append((alone - chance, position, item.player_id))

    ranks = {}
    for day in by_day.values():
        players = set()
        for _, position, player_id in sorted(day):
            if player_id not in players and len(players) < PICKS_PER_DAY:
                players.add(player_id)
                ranks[position] = len(players)
    return ranks


@dataclass(frozen=True)
class Quote:
    bookmaker: str
    side: str
    american_odds: int


def bet_value(win: float, tie: float, american_odds: int) -> float:
    """The average profit from betting 100, or loss if negative. A tie returns the stake."""
    profit = float(to_decimal(OddsFormat.AMERICAN, american_odds)) - 1
    return 100 * (win * profit - (1 - win - tie))


def market_chances(quotes: Iterable[Quote]) -> dict[str, float]:
    """What sportsbooks think each side's chance is, without their margin. Averages every
    sportsbook that offers both sides."""
    by_bookmaker = defaultdict(dict)
    for quote in quotes:
        by_bookmaker[quote.bookmaker][quote.side] = to_decimal(
            OddsFormat.AMERICAN, quote.american_odds
        )
    chances = defaultdict(list)
    for sides in by_bookmaker.values():
        if len(sides) == 2:
            fair = remove_margin(list(sides.values())).fair_probabilities
            for side, chance in zip(sides, fair, strict=True):
                chances[side].append(float(chance))
    return {side: mean(values) for side, values in chances.items()}


@lru_cache(maxsize=100_000)
def average_alone(stat: str, season_average: float, line: float, over: bool) -> float:
    """The chance of going over (or under) if all you knew was the season average."""
    chances = line_chances(Stat(stat), season_average, line)
    return chances.over if over else chances.under
