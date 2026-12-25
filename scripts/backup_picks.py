"""Copies your saved picks to a file, because they can't be loaded again from anywhere.

Back up: .venv\\Scripts\\python -m scripts.backup_picks
Restore: .venv\\Scripts\\python -m scripts.backup_picks --restore

The daily update backs up too. Each day gets its own file in the backups folder, and old
files are never deleted. Restoring adds missing picks and leaves the others alone.
"""

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import get_engine
from app.database.models import Game, Player, SavedPick, Team
from app.database.picks import find_same

FOLDER = Path(__file__).parent.parent / "backups"
PLAIN = ("stat", "line", "side", "american_odds", "chance")


def back_up(session: Session, folder: Path = FOLDER, today: dt.date | None = None) -> int:
    """Write every pick to today's file. Without picks, nothing is written, so an empty
    database never replaces a good backup."""
    picks = session.scalars(select(SavedPick).order_by(SavedPick.id)).all()
    if not picks:
        return 0
    rows = [
        {name: getattr(pick, name) for name in PLAIN}
        | {
            "saved_at": pick.saved_at.isoformat(),
            # Our own IDs change if the database is rebuilt, but the providers' don't.
            "game": _reference(session, Game, pick.game_id),
            "team": _reference(session, Team, pick.team_id),
            "player": _reference(session, Player, pick.player_id),
        }
        for pick in picks
    ]
    folder.mkdir(exist_ok=True)
    path = folder / f"picks-{today or dt.date.today()}.json"
    # Written under another name first, so a crash can't leave half a file.
    unfinished = path.with_suffix(".tmp")
    unfinished.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    unfinished.replace(path)
    return len(rows)


def restore(session: Session, folder: Path = FOLDER) -> tuple[int, int]:
    """Add missing picks from the newest file. Returns how many were added, and how many
    couldn't be because their game or player isn't loaded."""
    files = sorted(folder.glob("picks-*.json"))
    if not files:
        return 0, 0
    added = unknown = 0
    for row in json.loads(files[-1].read_text(encoding="utf-8")):
        game = _find(session, Game, row["game"])
        team = _find(session, Team, row["team"])
        player = _find(session, Player, row["player"])
        if game is None or team is None or (row["player"] and player is None):
            unknown += 1
            continue
        pick = SavedPick(
            **{name: row[name] for name in PLAIN},
            saved_at=dt.datetime.fromisoformat(row["saved_at"]),
            game_id=game,
            team_id=team,
            player_id=player,
        )
        if find_same(session, pick) is None:
            session.add(pick)
            session.flush()
            added += 1
    session.commit()
    return added, unknown


def _reference(session: Session, table: type, row_id: int | None) -> list[str] | None:
    if row_id is None:
        return None
    row = session.get_one(table, row_id)
    return [row.provider, row.provider_id]


def _find(session: Session, table: type, reference: list[str] | None) -> int | None:
    if reference is None:
        return None
    provider, provider_id = reference
    return session.scalar(
        select(table.id).where(table.provider == provider, table.provider_id == provider_id)
    )


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Back up or restore your saved picks.")
    parser.add_argument("--restore", action="store_true", help="add missing picks back")
    with Session(get_engine()) as session:
        if parser.parse_args(arguments).restore:
            added, unknown = restore(session)
            print(f"{added} picks restored")
            if unknown:
                print(f"{unknown} skipped: load their games and players first, then try again")
        else:
            print(f"{back_up(session)} saved picks backed up")
    return 0


if __name__ == "__main__":
    sys.exit(main())
