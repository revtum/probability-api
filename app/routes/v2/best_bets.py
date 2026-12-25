"""v2 endpoint for the most useful picks for a day."""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Query

from app.calculations.best_bets import CUSHION, MIN_WINNER_CHANCE, PICKS_PER_DAY, average_alone
from app.database import queries
from app.presentation.best_bets import compare_odds, pick_value_bets
from app.presentation.lineup import LineupChanges, rank_changed_bets
from app.presentation.player_stats import present_upcoming_stat
from app.providers.base import SCHEDULED
from app.routes.dependencies import Current, DatabaseSession, Now, Today
from app.routes.v2.lineups import predict_matches
from app.routes.v2.params import BestBetsParams, CompareOddsParams
from app.schemas.v2.best_bets import BestBets, BestPlayerBet, OddsComparison, PickRecord
from app.schemas.v2.common import Item, ItemList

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
    average. Questionable players are left out. Marking players as out or playing redoes
    both lists, and hidden bets are replaced by the next best ones.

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
        games = [game for game in games if not queries.has_started(game, now)]
        matches = predict_matches(session, games, current, params)
        winners = [match for match in matches if match.prediction.confidence >= MIN_WINNER_CHANCE]
        winners.sort(key=lambda match: -match.prediction.confidence)
        players = _players(session, date, now, params)
        odds = _odds(session, date, now)
    picks, correct, confidence = queries.best_bets_record(session, params.bets)
    return Item(
        data=BestBets(
            game_date=date,
            available_dates=dates,
            data_updated_at=queries.last_updated(session),
            injury_report_date=queries.newest_injury_report(session),
            odds_loaded_at=max((row.odds.fetched_at for row in odds), default=None),
            cushion=CUSHION,
            value_bets=pick_value_bets(compare_odds(odds, current), PICKS_PER_DAY),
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


@router.get(
    "/compare",
    summary="Compare sportsbooks",
)
def compare_sportsbooks(
    session: DatabaseSession,
    current: Current,
    today: Today,
    now: Now,
    params: Annotated[CompareOddsParams, Query()],
) -> ItemList[OddsComparison]:
    """Every loaded bet for a day, with each sportsbook's line and odds, the best side and
    where it pays most. Best first. Questionable players are left out."""
    dates = queries.scheduled_dates(session, today, today + dt.timedelta(days=6), now)
    date = params.date or (dates[0] if dates else None)
    comparisons = compare_odds(_odds(session, date, now), current) if date else []
    page = comparisons[params.offset : params.offset + params.page_size]
    return ItemList(data=page, meta=params.meta(len(comparisons)))


def _odds(session: DatabaseSession, date: dt.date, now: dt.datetime) -> list[queries.OddsRow]:
    rows = queries.list_odds(session, date)
    return [row for row in rows if not queries.has_started(row.game, now)]


def _players(
    session: DatabaseSession, date: dt.date, now: dt.datetime, params: BestBetsParams
) -> list[BestPlayerBet]:
    changes = None
    if params.out or params.playing or params.hide:
        game_ids = set(queries.scheduled_game_ids(session, date))
        shares = [share for share, _ in queries.list_shares(session, game_ids)]
        changes = LineupChanges(shares, params.out_ids, params.playing_ids)
    _, rows = queries.search_stats(
        session,
        finished=False,
        # The stored ranks don't know about changes, so then everyone is ranked again.
        best_bets=None if changes else params.bets,
        date_from=date,
        date_to=date,
        sort="startsAt" if changes else "bestBetRank",
        limit=20_000,
    )
    if changes:
        rows = rank_changed_bets(rows, changes, params.bets, params.hidden_bets)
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
