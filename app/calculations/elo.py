"""Elo ratings: a simple way to turn past results into win probabilities.

Every team has a rating, starting at 1500. The gap between two ratings gives the
chance of winning. After each game the winner takes points from the loser, and
an upset moves more points than an expected win.

Nothing in this file knows about the web or the database.
"""

import math
from collections.abc import Iterable
from dataclasses import dataclass

AVERAGE_RATING = 1500.0


@dataclass(frozen=True)
class EloSettings:
    # How far one game can move a rating.
    k: float
    # Rating points added to the home team.
    home_advantage: float
    # How much of the gap from average a team keeps from one season to the next.
    carryover: float
    # Whether bigger wins move ratings more.
    use_margin: bool


@dataclass(frozen=True)
class FinishedGame:
    season: int
    home_team_id: int
    away_team_id: int
    home_score: int
    away_score: int
    neutral: bool = False
    game_id: int | None = None


@dataclass(frozen=True)
class Prediction:
    season: int
    probability: float
    home_won: bool
    game_id: int | None = None


class EloModel:
    def __init__(self, settings: EloSettings) -> None:
        self.settings = settings
        self.ratings: dict[int, float] = {}
        self._season: int | None = None

    def rating(self, team_id: int) -> float:
        return self.ratings.get(team_id, AVERAGE_RATING)

    def home_win_probability(self, home_id: int, away_id: int, neutral: bool = False) -> float:
        return 1 / (1 + 10 ** (-self._home_edge(home_id, away_id, neutral) / 400))

    def begin_season(self, season: int) -> None:
        """Pull ratings toward average, because teams change over the summer."""
        if self._season is not None and season > self._season:
            for team_id, rating in self.ratings.items():
                kept = self.settings.carryover * (rating - AVERAGE_RATING)
                self.ratings[team_id] = AVERAGE_RATING + kept
        self._season = season

    def update(self, game: FinishedGame) -> None:
        """Learn from one finished game."""
        home, away = game.home_team_id, game.away_team_id
        home_won = game.home_score > game.away_score
        expected = self.home_win_probability(home, away, game.neutral)
        change = self.settings.k * (home_won - expected)
        if self.settings.use_margin:
            edge = self._home_edge(home, away, game.neutral)
            change *= _margin_multiplier(
                abs(game.home_score - game.away_score), edge if home_won else -edge
            )
        self.ratings[home] = self.rating(home) + change
        self.ratings[away] = self.rating(away) - change

    def _home_edge(self, home_id: int, away_id: int, neutral: bool) -> float:
        advantage = 0 if neutral else self.settings.home_advantage
        return self.rating(home_id) + advantage - self.rating(away_id)


def _margin_multiplier(margin: int, winner_edge: float) -> float:
    """Count bigger wins more, but with less and less extra for each point.

    The second part shrinks the effect for strong favourites, who are expected
    to win by a lot. Without it their ratings would keep inflating.
    """
    return math.log(margin + 1) * 2.2 / (winner_edge * 0.001 + 2.2)


def replay(
    games: Iterable[FinishedGame], settings: EloSettings
) -> tuple[EloModel, list[Prediction]]:
    """Go through games in date order, predicting each one before learning from it.

    Predicting first matters: otherwise the model would be marked on results it
    had already seen.
    """
    model = EloModel(settings)
    predictions = []
    for game in games:
        model.begin_season(game.season)
        probability = model.home_win_probability(
            game.home_team_id, game.away_team_id, game.neutral
        )
        predictions.append(
            Prediction(
                game.season, probability, game.home_score > game.away_score, game.game_id
            )
        )
        model.update(game)
    return model, predictions
