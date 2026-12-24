"""Win-loss records. Nothing in this file knows about the web or the database."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Record:
    wins: int
    losses: int

    @property
    def games_played(self) -> int:
        return self.wins + self.losses

    @property
    def win_percentage(self) -> float | None:
        """From 0 to 1, or None if no games were played."""
        return self.wins / self.games_played if self.games_played else None


def calculate_record(scores: list[tuple[int, int]]) -> Record:
    """Each score is (team's points, opponent's points). NBA games can't be tied."""
    wins = sum(1 for own, opponent in scores if own > opponent)
    return Record(wins=wins, losses=len(scores) - wins)
