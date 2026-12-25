"""Presents saved picks with their results."""

from statistics import mean

from app.calculations.pick_tracker import (
    PickResult,
    accuracy_range,
    break_even_rate,
    profit_per_100,
    settle,
)
from app.calculations.player_stats import Stat, stat_values
from app.database.queries import SavedPickRow
from app.presentation.common import present_status, team_ref
from app.providers.base import FINAL
from app.schemas.v2.common import MatchStatus
from app.schemas.v2.picks import PickSummary, SavedPick
from app.schemas.v2.player_stats import MatchRef, PlayerRef


def present_pick(row: SavedPickRow) -> SavedPick:
    pick, game = row.pick, row.game
    result, actual = _result(row)
    is_home = pick.team_id == game.home_team_id
    is_done = result != PickResult.PENDING
    profit = None
    if is_done and pick.american_odds is not None:
        profit = round(profit_per_100(result, pick.american_odds), 2)
    return SavedPick(
        id=pick.id,
        saved_at=pick.saved_at,
        match=MatchRef(id=game.id, game_date=game.date, starts_at=game.start_time),
        player=PlayerRef(id=pick.player_id, name=row.player_name) if pick.player_id else None,
        team=team_ref(game.home_team if is_home else game.away_team),
        opponent=team_ref(game.away_team if is_home else game.home_team),
        is_home=is_home,
        stat=pick.stat,
        pick=pick.side,
        line=pick.line,
        american_odds=pick.american_odds,
        chance=round(pick.chance, 4),
        result=result,
        actual=actual,
        profit_per_100=profit,
    )


def _result(row: SavedPickRow) -> tuple[PickResult, int | None]:
    pick, game = row.pick, row.game
    if present_status(game.status) == MatchStatus.CANCELED:
        return PickResult.VOID, None
    if game.status != FINAL:
        return PickResult.PENDING, None
    if pick.player_id is None:
        home_won = game.home_score > game.away_score
        won = home_won == (pick.team_id == game.home_team_id)
        return (PickResult.WON if won else PickResult.LOST), None
    if row.box_score is None:
        # Scores load before player stats, so wait until the game has some.
        return (PickResult.VOID if row.has_player_stats else PickResult.PENDING), None
    actual = stat_values(vars(row.box_score))[Stat(pick.stat)]
    return settle(pick.side, pick.line, actual), actual


def summarize_picks(picks: list[SavedPick]) -> PickSummary:
    finished = [item for item in picks if item.result in (PickResult.WON, PickResult.LOST)]
    correct = _count_won(finished)
    low, high = accuracy_range(correct, len(finished)) if finished else (None, None)
    priced = [item for item in finished if item.american_odds is not None]
    return PickSummary(
        saved=len(picks),
        pending=sum(item.result == PickResult.PENDING for item in picks),
        correct=correct,
        wrong=len(finished) - correct,
        accuracy=round(correct / len(finished), 4) if finished else None,
        accuracy_low=round(low, 4) if finished else None,
        accuracy_high=round(high, 4) if finished else None,
        expected_accuracy=round(mean(item.chance for item in finished), 4) if finished else None,
        picks_with_odds=len(priced),
        break_even_accuracy=(
            round(mean(break_even_rate(item.american_odds) for item in priced), 4)
            if priced
            else None
        ),
        accuracy_with_odds=round(_count_won(priced) / len(priced), 4) if priced else None,
        profit_per_100=(
            round(mean(item.profit_per_100 for item in priced), 2) if priced else None
        ),
    )


def _count_won(picks: list[SavedPick]) -> int:
    return sum(item.result == PickResult.WON for item in picks)
