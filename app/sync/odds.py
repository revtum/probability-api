"""Loads sportsbook odds for the next day with games. Only the newest odds are kept.

Run with: .venv\\Scripts\\python -m app.sync.odds

The free plan has 500 credits a month. A run uses 1 for game winners, then 1 for each stat
in each game. It never spends more than an even share of what's left for the month.
"""

import calendar
import datetime as dt
import re
import sys
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from sqlalchemy import delete, insert, select
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session, joinedload

from app.calculations.player_stats import Stat
from app.config import get_settings
from app.database.connection import get_engine
from app.database.models import BettingOdds, Game, Player, StatProjection
from app.database.queries import has_started
from app.providers.base import SCHEDULED, ProviderError
from app.providers.the_odds_api import Offer, TheOddsApiClient

NEW_YORK = ZoneInfo("America/New_York")
# Loaded for every game if there are enough credits, after the stats in the best picks.
EXTRA_STATS = (
    Stat.POINTS,
    Stat.REBOUNDS,
    Stat.ASSISTS,
    Stat.POINTS_REBOUNDS_ASSISTS,
    Stat.THREES,
)
TEAM_NAMES = {"losangelesclippers": "laclippers"}


@dataclass(frozen=True)
class OddsResult:
    date: dt.date | None
    games: int
    offers: int
    unknown_players: list[str]


def sync_odds(session: Session, provider: TheOddsApiClient, now: dt.datetime) -> OddsResult:
    today = now.astimezone(NEW_YORK).date()
    games = session.scalars(
        select(Game)
        .options(joinedload(Game.home_team), joinedload(Game.away_team))
        .where(Game.status == SCHEDULED, Game.date >= today)
        .order_by(Game.date, Game.id)
    ).all()
    games = [game for game in games if not has_started(game, now)]
    if not games:
        return OddsResult(None, 0, 0, [])
    date = games[0].date
    # Matched by both teams and the day in New York.
    wanted = {
        (_team(game.home_team.full_name), _team(game.away_team.full_name)): game
        for game in games
        if game.date == date
    }
    start = dt.datetime.combine(date, dt.time(), NEW_YORK)
    events = provider.fetch_winner_odds(max(start, now), start + dt.timedelta(days=1))

    stats, players = _best_bet_stats(session, date), _players(session, date)
    matched = []
    for event in events:
        game = wanted.get((_team(event.home_team), _team(event.away_team)))
        if game is not None and event.start_time > now:
            matched.append((event, game))
    stats = choose_stats(
        [game.id for _, game in matched], stats, daily_share(provider.credits_left, today)
    )
    rows, unknown = [], set()
    for event, game in matched:
        for offer in event.offers:
            side = "home" if _team(offer.name) == _team(event.home_team) else "away"
            rows.append(_row(game.id, None, side, offer, now))
        if stats[game.id]:
            for offer in provider.fetch_player_odds(event.provider_id, stats[game.id]):
                player_id = players[game.id].get(plain_name(offer.name))
                if player_id is None:
                    unknown.add(offer.name)
                else:
                    rows.append(_row(game.id, player_id, offer.side, offer, now))

    session.execute(delete(BettingOdds))
    if rows:
        session.execute(insert(BettingOdds), rows)
    session.commit()
    return OddsResult(date, len(matched), len(rows), sorted(unknown))


def daily_share(credits_left: int | None, today: dt.date) -> int:
    """How many credits today can use. They reset on the first of the month."""
    if credits_left is None:
        return 0
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    return credits_left // (days_in_month - today.day + 1)


def choose_stats(
    game_ids: list[int], best: dict[int, set[Stat]], credits: int
) -> dict[int, set[Stat]]:
    """Which stats to load for each game: the best picks first, then the popular ones."""
    wanted = [(game, stat) for game in game_ids for stat in sorted(best.get(game, ()))]
    wanted += [(game, stat) for stat in EXTRA_STATS for game in game_ids]
    chosen = defaultdict(set)
    for game, stat in list(dict.fromkeys(wanted))[:credits]:
        chosen[game].add(stat)
    return chosen


def plain_name(name: str) -> str:
    """Make "P.J. Washington Jr." and "PJ Washington" the same, and remove accents."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[.'’]", "", text)
    words = re.sub(r"[^a-z0-9]+", " ", text).split()
    if len(words) > 2 and words[-1] in ("jr", "sr", "ii", "iii", "iv"):
        words.pop()
    return " ".join(words)


def _team(name: str) -> str:
    plain = re.sub(r"[^a-z0-9]", "", name.lower())
    return TEAM_NAMES.get(plain, plain)


def _best_bet_stats(session: Session, date: dt.date) -> dict[int, set[Stat]]:
    rows = session.execute(
        select(StatProjection.game_id, StatProjection.stat)
        .join(Game, Game.id == StatProjection.game_id)
        .where(Game.date == date, StatProjection.best_bet_rank.is_not(None))
    )
    result = defaultdict(set)
    for game_id, stat in rows:
        result[game_id].add(Stat(stat))
    return result


def _players(session: Session, date: dt.date) -> dict[int, dict[str, int]]:
    """Each game's players by plain name. A name shared by two players is left out."""
    rows = session.execute(
        select(StatProjection.game_id, Player.id, Player.name)
        .join(Player, Player.id == StatProjection.player_id)
        .join(Game, Game.id == StatProjection.game_id)
        .where(Game.date == date, StatProjection.stat == Stat.POINTS)
    )
    result = defaultdict(dict)
    for game_id, player_id, name in rows:
        names = result[game_id]
        names[plain_name(name)] = None if plain_name(name) in names else player_id
    return result


def _row(
    game_id: int, player_id: int | None, side: str, offer: Offer, now: dt.datetime
) -> dict:
    return {
        "game_id": game_id,
        "player_id": player_id,
        "stat": offer.stat.value if offer.stat else None,
        "side": side,
        "line": offer.line,
        "american_odds": offer.american_odds,
        "bookmaker": offer.bookmaker,
        "updated_at": offer.updated_at,
        "fetched_at": now,
    }


def main() -> int:
    api_key = get_settings().odds_api_key.get_secret_value()
    if not api_key:
        print(
            "Sportsbook odds skipped: ODDS_API_KEY is empty. Get a free key from "
            "https://the-odds-api.com and add it to the .env file."
        )
        return 0
    provider = TheOddsApiClient(api_key)
    try:
        with Session(get_engine()) as session:
            result = sync_odds(session, provider, dt.datetime.now(dt.UTC))
    except ProviderError as error:
        print(f"Odds not updated: {error}")
        return 1
    except OperationalError:
        print("Stopped: can't reach the database. Is Docker running?")
        return 1
    except ProgrammingError:
        print("Stopped: tables are missing. Run: .venv\\Scripts\\python -m alembic upgrade head")
        return 1
    if result.date is None:
        print("No upcoming games to load odds for")
        return 0
    print(f"{result.date}: {result.offers:,} odds for {result.games} games")
    if result.unknown_players:
        print(f"  Players without a prediction: {', '.join(result.unknown_players)}")
    if provider.credits_left is not None:
        print(f"  {provider.credits_left} free credits left this month")
    return 0


if __name__ == "__main__":
    sys.exit(main())
