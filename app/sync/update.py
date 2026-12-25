"""Brings everything up to date: this season's games, player stats, injuries
and sportsbook odds.

Run with: .venv\\Scripts\\python -m app.sync.update
"""

import datetime as dt
import sys

from app.sync import nba, odds, players


def main() -> int:
    season = nba.last_finished_seasons(dt.date.today(), 1)[0] + 1
    return nba.run([season]) or players.run([season]) or odds.main()


if __name__ == "__main__":
    sys.exit(main())
