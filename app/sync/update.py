"""Brings everything up to date: this season's games, player stats and injuries.

Run with: .venv\\Scripts\\python -m app.sync.update
"""

import datetime as dt
import sys

from app.sync import nba, players


def main() -> int:
    season = nba.last_finished_seasons(dt.date.today(), 1)[0] + 1
    return nba.run([season]) or players.run([season])


if __name__ == "__main__":
    sys.exit(main())
