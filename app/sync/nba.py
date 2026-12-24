"""Loads NBA seasons from the provider into the database.

Run with: .venv\\Scripts\\python -m app.sync.nba
Or choose seasons by the year they started: ... -m app.sync.nba 2024 2025
"""

import argparse
import datetime as dt
import sys
from collections import Counter
from dataclasses import asdict, dataclass

from sqlalchemy import select
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_engine
from app.database.models import Game, Team
from app.providers.balldontlie import BalldontlieClient
from app.providers.base import (
    FINAL,
    GameData,
    NbaProvider,
    ProviderError,
    SeasonType,
    TeamData,
)

GAMES_PER_TEAM = 82
FIRST_NBA_SEASON = 1946


@dataclass(frozen=True)
class SyncResult:
    added: int
    updated: int
    skipped_ids: list[str]


def sync_season(session: Session, provider: NbaProvider, season: int) -> SyncResult:
    """Fetch one season and save it. Running it again updates the same rows.

    Everything is saved in one transaction, so a failure leaves no half-loaded season.
    """
    data = provider.fetch_season(season)
    fetched_at = dt.datetime.now(dt.UTC)
    teams = _save_teams(session, provider.name, data.games, fetched_at)

    provider_ids = [game.provider_id for game in data.games]
    existing = {
        game.provider_id: game
        for game in session.scalars(
            select(Game).where(
                Game.provider == provider.name, Game.provider_id.in_(provider_ids)
            )
        )
    }
    added = 0
    for game in data.games:
        row = existing.get(game.provider_id)
        if row is None:
            row = Game(provider=provider.name, provider_id=game.provider_id)
            session.add(row)
            added += 1
        row.season = game.season
        row.season_type = game.season_type
        row.date = game.date
        row.start_time = game.start_time
        row.status = game.status
        row.home_team = teams[game.home_team.provider_id]
        row.away_team = teams[game.away_team.provider_id]
        row.home_score = game.home_score
        row.away_score = game.away_score
        row.fetched_at = fetched_at
    session.commit()
    return SyncResult(
        added=added, updated=len(data.games) - added, skipped_ids=data.skipped_ids
    )


def _save_teams(
    session: Session, provider_name: str, games: list[GameData], fetched_at: dt.datetime
) -> dict[str, Team]:
    """Save every team that appears in the games. Returns them by provider ID."""
    incoming: dict[str, TeamData] = {}
    for game in games:
        incoming[game.home_team.provider_id] = game.home_team
        incoming[game.away_team.provider_id] = game.away_team

    rows = {
        team.provider_id: team
        for team in session.scalars(select(Team).where(Team.provider == provider_name))
    }
    for provider_id, team in incoming.items():
        if provider_id not in rows:
            rows[provider_id] = Team(provider=provider_name)
            session.add(rows[provider_id])
        for field, value in asdict(team).items():
            setattr(rows[provider_id], field, value)
        rows[provider_id].fetched_at = fetched_at
    # Send the teams to the database now, so games can refer to them.
    session.flush()
    return rows


def find_incomplete_teams(session: Session, season: int) -> dict[str, int]:
    """Teams whose number of finished regular-season games isn't 82."""
    counts: Counter[str] = Counter()
    games = session.scalars(
        select(Game).where(
            Game.season == season,
            Game.season_type == SeasonType.REGULAR,
            Game.status == FINAL,
        )
    )
    for game in games:
        counts[game.home_team.abbreviation] += 1
        counts[game.away_team.abbreviation] += 1
    return {
        team: count for team, count in sorted(counts.items()) if count != GAMES_PER_TEAM
    }


def last_finished_seasons(today: dt.date, how_many: int) -> list[int]:
    """Start years of the latest finished seasons, treating 1 July as the end."""
    latest = today.year - 1 if today.month >= 7 else today.year - 2
    return list(range(latest - how_many + 1, latest + 1))


def main() -> int:
    today = dt.date.today()
    finished = last_finished_seasons(today, 5)
    parser = argparse.ArgumentParser(description="Load NBA seasons into the database.")
    parser.add_argument(
        "seasons",
        nargs="*",
        type=int,
        default=finished,
        help="years the seasons started, such as 2024 for 2024-25 "
        "(default: the last five finished seasons)",
    )
    seasons = parser.parse_args().seasons
    if not all(FIRST_NBA_SEASON <= season <= today.year for season in seasons):
        parser.error(f"seasons must be between {FIRST_NBA_SEASON} and {today.year}")
    return run(seasons)


def run(seasons: list[int]) -> int:
    last_finished = last_finished_seasons(dt.date.today(), 1)[0]
    api_key = get_settings().balldontlie_api_key.get_secret_value()
    if not api_key:
        print("BALLDONTLIE_API_KEY is empty. Add your key to the .env file.")
        return 1

    provider = BalldontlieClient(api_key)
    print("The free plan is slow: expect about 3 to 4 minutes per season.", flush=True)
    try:
        with Session(get_engine()) as session:
            # Fail now, not after minutes of downloading, if the tables are missing.
            session.execute(select(Game.id).limit(1))
            session.rollback()
            for season in seasons:
                print(f"{season}-{(season + 1) % 100:02}: loading...", flush=True)
                result = sync_season(session, provider, season)
                print(f"  {result.added} games added, {result.updated} updated")
                if result.skipped_ids:
                    print(f"  Skipped, impossible score: {', '.join(result.skipped_ids)}")
                if season <= last_finished:
                    _print_completeness(session, season)
                session.rollback()
    except ProviderError as error:
        print(f"Stopped: {error}")
        return 1
    except OperationalError:
        print("Stopped: can't reach the database. Is Docker running?")
        return 1
    except ProgrammingError:
        print("Stopped: tables are missing. Run: .venv\\Scripts\\python -m alembic upgrade head")
        return 1
    return 0


def _print_completeness(session: Session, season: int) -> None:
    incomplete = find_incomplete_teams(session, season)
    if incomplete:
        details = ", ".join(f"{team} {count}" for team, count in incomplete.items())
        print(f"  Check: these teams don't have 82 regular-season games: {details}")
        print("  This is expected only for shortened seasons and older eras.")
    else:
        print("  Check passed: every team has 82 regular-season games")


if __name__ == "__main__":
    sys.exit(main())
