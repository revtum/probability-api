"""v2 endpoints for tracking your own picks. Nothing here places a bet."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.calculations.pick_tracker import PickResult
from app.calculations.player_stats import Stat, line_chances
from app.database import picks as saved_picks
from app.database import queries
from app.database.models import Game, SavedPick as SavedPickTable
from app.presentation.lineup import LineupChanges, win_edge_change
from app.presentation.matches import present_predicted_match
from app.presentation.picks import present_pick, summarize_picks
from app.providers.base import SCHEDULED
from app.routes.dependencies import Current, DatabaseSession, Now
from app.routes.v2.params import PicksParams
from app.schemas.v2.common import Item, ItemList
from app.schemas.v2.picks import NewPick, PickSummary, SavedPick

router = APIRouter(prefix="/picks", tags=["v2 my picks"])


@router.get(
    "",
    summary="List saved picks",
)
def list_picks(
    session: DatabaseSession, params: Annotated[PicksParams, Query()]
) -> ItemList[SavedPick]:
    """Your saved picks with their results, newest games first. Results appear after the
    next data update."""
    picks = [present_pick(row) for row in saved_picks.list_picks(session)]
    if params.status is not None:
        wants_pending = params.status == "pending"
        picks = [
            item for item in picks if (item.result == PickResult.PENDING) == wants_pending
        ]
    page = picks[params.offset : params.offset + params.page_size]
    return ItemList(data=page, meta=params.meta(len(picks)))


@router.get(
    "/summary",
    summary="Score saved picks",
)
def get_pick_summary(session: DatabaseSession) -> Item[PickSummary]:
    """How often your picks were right, next to what the model expected and what your odds
    need. Small samples mostly show luck."""
    return Item(
        data=summarize_picks([present_pick(row) for row in saved_picks.list_picks(session)])
    )


@router.post(
    "",
    status_code=201,
    summary="Save a pick",
)
def save_pick(
    session: DatabaseSession, current: Current, now: Now, new: NewPick
) -> Item[SavedPick]:
    """Write down a pick before its game starts, with the model's chance at that moment.
    Saving the same pick again replaces its odds and chance. It doesn't place a bet."""
    game = queries.get_game(session, new.match_id)
    if game is None or game.status != SCHEDULED or queries.has_started(game, now):
        raise HTTPException(status_code=404, detail="There is no upcoming match with this ID")
    pick = SavedPickTable(
        game_id=game.id,
        player_id=new.player_id,
        stat=new.stat,
        line=new.line,
        american_odds=new.american_odds,
        saved_at=now,
    )
    out, playing = set(new.out), set(new.playing) - set(new.out)
    if new.player_id is None:
        pick.side = "win"
        pick.team_id = game.home_team_id if new.side == "home" else game.away_team_id
        pick.chance = _win_chance(session, current, game, new.side, out, playing)
    else:
        pick.side = new.side
        _add_player_chance(session, pick, out, playing)
    return Item(data=present_pick(saved_picks.save_pick(session, pick)))


@router.delete(
    "/{pickId}",
    status_code=204,
    summary="Delete a saved pick",
)
def delete_pick(session: DatabaseSession, pickId: int) -> None:  # noqa: N803
    """Remove a pick you saved by mistake. This can't be undone."""
    if not saved_picks.delete_pick(session, pickId):
        raise HTTPException(status_code=404, detail=f"No saved pick has the id {pickId}")


def _win_chance(
    session: DatabaseSession,
    current: Current,
    game: Game,
    side: str,
    out: set[int],
    playing: set[int],
) -> float:
    change = win_edge_change(game, queries.list_lineup_players(session, {game.id}), out, playing)
    home = present_predicted_match(game, current, change).prediction.home_win_probability
    return home if side == "home" else 1 - home


def _add_player_chance(
    session: DatabaseSession, pick: SavedPickTable, out: set[int], playing: set[int]
) -> None:
    projection = queries.get_projection(session, pick.game_id, pick.player_id, pick.stat)
    if projection is None or pick.player_id in out:
        raise HTTPException(status_code=404, detail="There is no prediction for this player")
    shares = [share for share, _ in queries.list_shares(session, {pick.game_id})]
    value = LineupChanges(shares, out, playing).projection(projection)
    chances = line_chances(Stat(pick.stat), value, pick.line)
    pick.team_id = projection.team_id
    pick.chance = chances.over if pick.side == "over" else chances.under
