"""Learns the player model's weights and checks them.

Run with: .venv\\Scripts\\python -m app.predictions.train_players

Everything is learned from 2021-22 to 2024-25. To measure it fairly along the way, 2023-24 is
predicted from the seasons before it, and 2024-25 the same way. Later seasons are only for
testing. Don't add them here to get a better score: the score would stop meaning anything.
"""

import math
import sys
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import betainc, gammaln
from sqlalchemy.orm import Session

from app.calculations.best_bets import (
    MIN_POINTS_AVERAGE,
    MIN_SEASON_GAMES,
    MIN_STAT_AVERAGE,
)
from app.calculations.lineups import LineupGame
from app.calculations.player_facts import STATS, FactsTracker
from app.calculations.player_model import FactsTable
from app.calculations.player_stats import Stat, StatSettings, save_settings
from app.database.connection import get_engine
from app.sync.players import load_games

LAST_TRAINING_SEASON = 2024
CHECKED_SEASONS = (2023, 2024)
# Keeps weights small unless the evidence for them is strong.
RIDGE = 300


@dataclass(frozen=True)
class Examples:
    table: FactsTable
    season: np.ndarray
    # One column per stat.
    actual: np.ndarray


def collect(games: list[LineupGame]) -> Examples:
    """Facts before every training game, using who really was missing."""
    tracker = FactsTracker()
    rows, seasons, actual = [], [], []
    for game in games:
        if game.season > LAST_TRAINING_SEASON:
            break
        tracker.begin_season(game.season)
        for team_id, lines in (
            (game.home_team_id, game.home_players),
            (game.away_team_id, game.away_players),
        ):
            results = {line.player_id: line.stats for line in lines}
            facts = tracker.facts(game, team_id, results, tracker.missing_from(team_id, lines))
            for player_id, item in facts.items():
                rows.append(item)
                seasons.append(game.season)
                actual.append([results[player_id][stat] for stat in STATS])
        tracker.learn(game)
    return Examples(FactsTable(rows), np.array(seasons), np.array(actual, dtype=float))


def learn(examples: Examples, stat: Stat) -> tuple[StatSettings, np.ndarray, float]:
    """The stat's settings, then its log loss and accuracy on the checked seasons."""
    features = examples.table.features(stat)
    names = list(features)
    matrix = np.column_stack([features[name] for name in names]).astype(float)
    actual = examples.actual[:, STATS.index(stat)]
    averages = examples.table.columns["season_average"][:, STATS.index(stat)]
    line = np.floor(averages) + 0.5

    chances, results, regulars = [], [], []
    for season in CHECKED_SEASONS:
        past, now = examples.season < season, examples.season == season
        start, weights = _fit(matrix[past], actual[past])
        base, power = _fit_spread(actual[past], _predict(matrix[past], start, weights))
        chances.append(_over(_predict(matrix[now], start, weights), line[now], base, power))
        results.append(actual[now] > line[now])
        regulars.append(_can_be_a_pick(examples.table, averages)[now])
    chance, over = np.concatenate(chances), np.concatenate(results)
    regular = np.concatenate(regulars)
    trust = fit_trust(chance[regular], over[regular])
    trusted = _trusted(chance, trust)

    start, weights = _fit(matrix, actual)
    base, power = _fit_spread(actual, _predict(matrix, start, weights))
    settings = StatSettings(
        spread_base=round(float(base), 4),
        spread_power=round(float(power), 4),
        trust=round(float(trust), 3),
        start=round(float(start), 5),
        weights={
            name: round(float(weight), 5) for name, weight in zip(names, weights, strict=True)
        },
    )
    return settings, _log_loss(trusted, over), float(np.mean((trusted >= 0.5) == over))


def _can_be_a_pick(table: FactsTable, averages: np.ndarray) -> np.ndarray:
    """The players and stats that best bets are chosen from. Trust is learned from these,
    because the model is a little too sure about them and not about bench players."""
    points = table.columns["season_average"][:, STATS.index(Stat.POINTS)]
    return (
        (points >= MIN_POINTS_AVERAGE)
        & (table.columns["season_games"] >= MIN_SEASON_GAMES)
        & (averages >= MIN_STAT_AVERAGE)
    )


def fit_trust(chance: np.ndarray, over: np.ndarray) -> float:
    """How far to believe the chances: 1 is fully, and lower pulls them towards 50%."""
    return minimize_scalar(
        lambda value: _log_loss(_trusted(chance, value), over), bounds=(0.5, 1), method="bounded"
    ).x


def _fit(matrix: np.ndarray, actual: np.ndarray) -> tuple[float, np.ndarray]:
    """Poisson regression, solved with Newton's method."""
    average, size = matrix.mean(0), matrix.std(0) + 1e-9
    scaled = np.column_stack([np.ones(len(matrix)), (matrix - average) / size])
    penalty = np.eye(scaled.shape[1]) * RIDGE
    penalty[0, 0] = 0
    weights = np.zeros(scaled.shape[1])
    weights[0] = math.log(actual.mean())
    for _ in range(15):
        expected = np.exp(np.clip(scaled @ weights, -6, 5))
        step = np.linalg.solve(
            (scaled * expected[:, None]).T @ scaled + penalty,
            scaled.T @ (actual - expected) - penalty @ weights,
        )
        weights += step
        if abs(step).max() < 1e-5:
            break
    unscaled = weights[1:] / size
    return weights[0] - unscaled @ average, unscaled


def _predict(matrix: np.ndarray, start: float, weights: np.ndarray) -> np.ndarray:
    return np.exp(np.clip(start + matrix @ weights, -5, 5))


def _fit_spread(actual: np.ndarray, expected: np.ndarray) -> tuple[float, float]:
    """The spread that makes past results most likely. Every third game is plenty."""
    actual, expected = actual[::3], np.maximum(expected[::3], 0.02)

    def surprise(values: np.ndarray) -> float:
        spread = 1 + math.exp(values[0]) * expected ** values[1]
        shape = expected / (spread - 1)
        return -np.mean(
            gammaln(actual + shape)
            - gammaln(shape)
            - shape * np.log(spread)
            + actual * np.log((spread - 1) / spread)
        )

    best = minimize(surprise, [-0.5, 0.1], method="Nelder-Mead").x
    return math.exp(best[0]), best[1]


def _over(expected: np.ndarray, line: np.ndarray, base: float, power: float) -> np.ndarray:
    expected = np.maximum(expected, 0.02)
    spread = 1 + base * expected**power
    return 1 - betainc(expected / (spread - 1), np.floor(line) + 1, 1 / spread)


def _trusted(chance: np.ndarray, trust: float) -> np.ndarray:
    chance = np.clip(chance, 1e-9, 1 - 1e-9)
    odds = (chance / (1 - chance)) ** trust
    return odds / (1 + odds)


def _log_loss(chance: np.ndarray, happened: np.ndarray) -> float:
    return float(-np.log(np.where(happened, chance, 1 - chance)).mean())


def main() -> int:
    with Session(get_engine()) as session:
        games, _ = load_games(session)
    missing = set(range(2021, LAST_TRAINING_SEASON + 1)) - {game.season for game in games}
    if missing:
        print(f"Stopped: these seasons are not loaded: {sorted(missing)}")
        return 1
    examples = collect(games)
    print(f"Learning from {len(examples.season):,} player games")
    settings = {}
    for stat in Stat:
        settings[stat], loss, accuracy = learn(examples, stat)
        print(f"  {stat:<22} log loss {loss:.4f}  right {accuracy:.1%}", flush=True)
    save_settings(settings)
    print("Saved. Now run: .venv\\Scripts\\python -m app.sync.players")
    return 0


if __name__ == "__main__":
    sys.exit(main())
