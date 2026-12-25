"""Redoes a game's player projections when somebody is marked as out or playing."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import replace

from app.calculations.best_bets import (
    MIN_CHANCE,
    MIN_POINTS_AVERAGE,
    MIN_SEASON_GAMES,
    average_alone,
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
        minutes = share = 0.0
        for player_id, minutes_change, share_change in self._by_team[row.team_id, row.stat]:
            # Projections already assume that the player plays.
            if player_id != row.player_id:
                minutes += minutes_change
                share += share_change
        return adjust(
            row.projection, row.minutes_effect * minutes + row.share_effect * share
        )


def win_edge_change(
    game: Game, roster: Iterable[LineupPlayerRow], out: set[int], playing: set[int]
) -> float:
    """How much more the lineups favour the home team than the win chance already expects."""
    teams = defaultdict(list)
    for row in roster:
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
        old = row.projection
        if old.player_id in changes.out:
            continue
        value = changes.projection(old)
        over = line_chances(Stat(old.stat), value, old.line).over
        # A copy, so the database's own row stays as it is.
        new = StatProjection(
            game_id=old.game_id,
            team_id=old.team_id,
            player_id=old.player_id,
            stat=old.stat,
            projection=value,
            season_average=old.season_average,
            season_games=old.season_games,
            line=old.line,
            over_probability=over,
        )
        questionable = row.is_questionable and old.player_id not in changes.playing
        shown = present_upcoming_stat(
            replace(row, projection=new, is_questionable=questionable),
            recent.get(old.player_id, []),
        )
        alone = average_alone(old.stat, old.season_average, old.line, over >= 0.5)
        picks.append(
            LineupPick(
                **shown.model_dump(),
                average_alone_probability=round(alone, 4),
                projection_before=round(old.projection, 1),
                is_strong=(
                    max(over, 1 - over) >= MIN_CHANCE
                    and not questionable
                    and old.season_games >= MIN_SEASON_GAMES
                    and points.get(old.player_id, 0) >= MIN_POINTS_AVERAGE
                ),
            )
        )
    return sorted(
        picks,
        key=lambda pick: (not pick.is_strong, pick.average_alone_probability - pick.confidence),
    )
