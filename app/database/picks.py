"""Reads and writes saved picks. These are the only rows the API itself changes."""

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database.models import Game, Player, PlayerGame, SavedPick
from app.database.queries import SavedPickRow


def list_picks(session: Session, pick_id: int | None = None) -> list[SavedPickRow]:
    """Every saved pick with what's needed to score it, newest games first."""
    query = (
        select(SavedPick, Game, Player.name, PlayerGame)
        .join(Game, Game.id == SavedPick.game_id)
        .outerjoin(Player, Player.id == SavedPick.player_id)
        .outerjoin(
            PlayerGame,
            (PlayerGame.game_id == SavedPick.game_id)
            & (PlayerGame.player_id == SavedPick.player_id),
        )
        .options(joinedload(Game.home_team), joinedload(Game.away_team))
        .order_by(Game.date.desc(), SavedPick.id.desc())
    )
    if pick_id is not None:
        query = query.where(SavedPick.id == pick_id)
    rows = session.execute(query).all()
    with_stats = set(
        session.scalars(
            select(PlayerGame.game_id)
            .where(PlayerGame.game_id.in_({game.id for _, game, _, _ in rows}))
            .distinct()
        )
    )
    return [
        SavedPickRow(pick, game, name, box_score, game.id in with_stats)
        for pick, game, name, box_score in rows
    ]


def find_same(session: Session, pick: SavedPick) -> SavedPick | None:
    """The saved pick on the same bet, whatever its odds."""
    same = [
        getattr(SavedPick, name).is_not_distinct_from(getattr(pick, name))
        for name in ("game_id", "team_id", "player_id", "stat", "side", "line")
    ]
    return session.scalar(select(SavedPick).where(*same))


def save_pick(session: Session, pick: SavedPick) -> SavedPickRow:
    """Add a pick, or update the odds and chance if the same one was saved before."""
    old = find_same(session, pick)
    if old is None:
        session.add(pick)
    else:
        old.american_odds, old.chance = pick.american_odds, pick.chance
        old.saved_at = pick.saved_at
        pick = old
    session.commit()
    return list_picks(session, pick.id)[0]


def delete_pick(session: Session, pick_id: int) -> bool:
    pick = session.get(SavedPick, pick_id) if 0 < pick_id < 2**31 else None
    if pick is None:
        return False
    session.delete(pick)
    session.commit()
    return True
