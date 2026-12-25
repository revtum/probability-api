"""v2 endpoint for the most useful picks for a day."""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Query

from app.calculations.best_bets import CUSHION, MIN_CHANCE, PICKS_PER_DAY, average_alone
from app.database import queries
from app.presentation.best_bets import present_value_bets
from app.presentation.matches import present_predicted_match
from app.presentation.player_stats import present_upcoming_stat
from app.providers.base import SCHEDULED
from app.routes.dependencies import Current, DatabaseSession, Now, Today
from app.routes.v2.params import BestBetsParams
from app.schemas.v2.best_bets import BestBets, BestPlayerBet, PickRecord
from app.schemas.v2.common import Item

router = APIRouter(prefix="/predictions/best-bets", tags=["v2 best bets"])


@router.get(
    "",
    summary="Get a day's best picks",
)
def get_best_bets(
    session: DatabaseSession,
    current: Current,
    today: Today,
    now: Now,
    params: Annotated[BestBetsParams, Query()],
) -> Item[BestBets]:
    """The most likely winners, and the player picks that say the most beyond a player's
    average. Questionable players are left out.

    A likely pick is only a good bet if the odds pay enough. If sportsbook odds are loaded,
    `valueBets` compares them with the model. Otherwise, compare each pick with the odds
    you're offered.
    """
    dates = queries.scheduled_dates(session, today, today + dt.timedelta(days=6), now)
    date = params.date or (dates[0] if dates else None)
    winners, players, odds = [], [], []
    if date is not None:
        _, games = queries.search_games(
            session, statuses={SCHEDULED}, date_from=date, date_to=date, limit=100
        )
        matches = [
            present_predicted_match(game, current) for game in games
            if not queries.has_started(game, now)
        ]
        winners = [match for match in matches if match.prediction.confidence >= MIN_CHANCE]
        winners.sort(key=lambda match: -match.prediction.confidence)
        players = _players(session, date, now)
        odds = [
            row for row in queries.list_odds(session, date)
            if not queries.has_started(row.game, now)
        ]
    picks, correct, confidence = queries.best_bets_record(session)
    return Item(
        data=BestBets(
            game_date=date,
            available_dates=dates,
            odds_loaded_at=max((row.odds.fetched_at for row in odds), default=None),
            cushion=CUSHION,
            value_bets=present_value_bets(odds, current, PICKS_PER_DAY),
            winners=winners,
            players=players,
            player_record=PickRecord(
                picks=picks,
                correct=correct,
                accuracy=round(correct / picks, 4) if picks else None,
                average_confidence=round(confidence, 4) if picks else None,
            ),
        )
    )


def _players(session: DatabaseSession, date: dt.date, now: dt.datetime) -> list[BestPlayerBet]:
    _, rows = queries.search_stats(
        session,
        finished=False,
        best_bets=True,
        date_from=date,
        date_to=date,
        sort="bestBetRank",
        limit=100,
    )
    rows = [row for row in rows if not queries.has_started(row.game, now)]
    recent = queries.recent_box_scores(session, {row.projection.player_id for row in rows})
    bets = []
    for row in rows:
        item = row.projection
        alone = average_alone(
            item.stat, item.season_average, item.line, item.over_probability >= 0.5
        )
        shown = present_upcoming_stat(row, recent.get(item.player_id, []))
        bets.append(
            BestPlayerBet(**shown.model_dump(), average_alone_probability=round(alone, 4))
        )
    return bets
