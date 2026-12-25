"""Redoes win chances and player projections when somebody is marked as out or playing."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import replace
from typing import Literal

from app.calculations.best_bets import (
    MIN_CHANCE,
    MIN_POINTS_AVERAGE,
    MIN_SEASON_GAMES,
    MIN_STAT_AVERAGE,
    POPULAR_STATS,
    Candidate,
    average_alone,
    rank_best_bets,
)
from app.calculations.lineups import lineup_quality
from app.calculations.player_model import adjust
from app.calculations.player_stats import Stat, line_chances
from app.database.models import Game, PlayerGame, PlayerShare, StatProjection
from app.database.models import LineupPlayer as LineupPlayerRow
from app.database.queries import StatRow
from app.presentation.common import team_ref
from app.presentation.player_stats import present_upcoming_stat
from app.schemas.v2.lineup import LineupPick, LineupPlayer
from app.schemas.v2.player_stats import PlayerRef

QUESTIONABLE_FROM = 0.4
COLUMNS = [column.name for column in StatProjection.__table__.columns if column.name != "id"]


class LineupChanges:
    """What the user knows about who plays, on top of the injury report."""

    def __init__(self, shares: Iterable[PlayerShare], out: set[int], playing: set[int]) -> None:
        self.out, self.playing = out, playing
        # How much more is missing than the projections expected, by team and stat.
        self._by_team = defaultdict(list)
        for share in shares:
            known = 1.0 if share.player_id in out else 0.0
            if share.player_id in out | playing:
                self._by_team[share.team_id, share.stat].append(
                    (
                        share.player_id,
                        (known - share.miss_chance) * share.minutes_share,
                        (known - share.miss_chance) * share.stat_share,
                    )
                )

    def projection(self, row: StatProjection) -> float:
        return adjust(row.projection, self._effect(row))

    def apply(self, row: StatRow) -> StatRow | None:
        """The same prediction with the changes, or None if the player is out."""
        old = row.projection
        if old.player_id in self.out:
            return None
        effect = self._effect(old)
        # A copy, so the database's own row stays as it is.
        new = StatProjection(**{name: getattr(old, name) for name in COLUMNS})
        new.projection = adjust(old.projection, effect)
        new.over_probability = line_chances(Stat(old.stat), new.projection, old.line).over
        if old.teammates_effect is not None:
            new.teammates_effect = old.teammates_effect + effect
        return replace(
            row,
            projection=new,
            is_questionable=row.is_questionable and old.player_id not in self.playing,
        )

    def _effect(self, row: StatProjection) -> float:
        """The change to the projection's logarithm."""
        minutes = share = 0.0
        for player_id, minutes_change, share_change in self._by_team[row.team_id, row.stat]:
            # Projections already assume that the player plays.
            if player_id != row.player_id:
                minutes += minutes_change
                share += share_change
        return row.minutes_effect * minutes + row.share_effect * share


def win_edge_change(
    game: Game, roster: Iterable[LineupPlayerRow], out: set[int], playing: set[int]
) -> float:
    """How much more the lineups favour the home team than the win chance already expects.
    The roster may include other games."""
    teams = defaultdict(list)
    for row in roster:
        if row.game_id == game.id:
            teams[row.team_id].append(row)

    def change(team_id: int) -> float:
        rows = teams[team_id]
        old = lineup_quality((row.usual_minutes, row.rating) for row in rows if row.is_expected)
        new = lineup_quality(
            (row.usual_minutes, row.rating)
            for row in rows
            if row.player_id not in out and (row.is_expected or row.player_id in playing)
        )
        return 0 if old is None or new is None else new - old

    return change(game.home_team_id) - change(game.away_team_id)


def present_roster(
    game: Game, shares: list[tuple[PlayerShare, str]], changes: LineupChanges
) -> list[LineupPlayer]:
    players = []
    for share, name in shares:
        if share.stat != Stat.POINTS:
            continue
        chance = share.miss_chance
        if share.player_id in changes.out | changes.playing:
            chance = 1.0 if share.player_id in changes.out else 0.0
        is_home = share.team_id == game.home_team_id
        players.append(
            LineupPlayer(
                player=PlayerRef(id=share.player_id, name=name),
                team=team_ref(game.home_team if is_home else game.away_team),
                usual_minutes=round(share.usual_minutes, 1),
                miss_probability=round(chance, 2),
                status=_status(chance),
            )
        )
    return sorted(players, key=lambda item: -item.usual_minutes)


def _status(miss_chance: float) -> str:
    if miss_chance == 1:
        return "out"
    return "questionable" if miss_chance >= QUESTIONABLE_FROM else "playing"


def present_lineup_picks(
    rows: list[StatRow], recent: dict[int, list[PlayerGame]], changes: LineupChanges
) -> list[LineupPick]:
    """Every stat for everyone who may play. Strong picks first, then those that say the
    most beyond a player's average."""
    points = {
        row.projection.player_id: row.projection.season_average
        for row in rows
        if row.projection.stat == Stat.POINTS
    }
    picks = []
    for row in rows:
        changed = changes.apply(row)
        if changed is None:
            continue
        old, over = row.projection, changed.projection.over_probability
        shown = present_upcoming_stat(changed, recent.get(old.player_id, []))
        alone = average_alone(old.stat, old.season_average, old.line, over >= 0.5)
        picks.append(
            LineupPick(
                **shown.model_dump(),
                average_alone_probability=round(alone, 4),
                projection_before=round(old.projection, 1),
                is_strong=(
                    max(over, 1 - over) >= MIN_CHANCE
                    and not changed.is_questionable
                    and old.season_games >= MIN_SEASON_GAMES
                    and points.get(old.player_id, 0) >= MIN_POINTS_AVERAGE
                    and old.season_average >= MIN_STAT_AVERAGE
                ),
            )
        )
    return sorted(
        picks,
        key=lambda pick: (not pick.is_strong, pick.average_alone_probability - pick.confidence),
    )


def rank_changed_bets(
    rows: list[StatRow],
    changes: LineupChanges,
    kind: Literal["all", "popular"],
    hidden: set[tuple[int, str]],
) -> list[StatRow]:
    """The day's best player bets with the changes, best first. rows is every stat for
    everyone that day, and the rules are the same as after an update. hidden holds the
    player and stat of bets to leave out, so the next best ones move up."""
    points = {
        (row.game.id, row.projection.player_id): row.projection.season_average
        for row in rows
        if row.projection.stat == Stat.POINTS
    }
    changed = [
        item
        for item in map(changes.apply, rows)
        if item is not None
        and not item.is_questionable
        and (item.projection.player_id, item.projection.stat) not in hidden
        and (kind == "all" or item.projection.stat in POPULAR_STATS)
    ]
    ranks = rank_best_bets(
        Candidate(
            date=item.game.date,
            player_id=item.projection.player_id,
            stat=item.projection.stat,
            season_average=item.projection.season_average,
            line=item.projection.line,
            over_probability=item.projection.over_probability,
            season_games=item.projection.season_games,
            points_average=points[item.game.id, item.projection.player_id],
        )
        for item in changed
    )
    return [changed[position] for position in sorted(ranks, key=ranks.get)]
