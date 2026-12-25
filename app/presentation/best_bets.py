"""Compares predictions with sportsbook odds."""

from collections import defaultdict
from collections.abc import Iterable

from app.calculations.best_bets import (
    CUSHION,
    MIN_BOOKMAKERS,
    MarketChance,
    Quote,
    bet_value,
    market_chances,
    verdict,
)
from app.calculations.player_stats import Stat, line_chances
from app.database.models import BettingOdds, StatProjection
from app.database.queries import OddsRow
from app.predictions.service import CurrentModel
from app.presentation.matches import present_predicted_match
from app.presentation.common import team_ref
from app.schemas.v2.best_bets import OddsComparison, SiteOdds, ValueBet
from app.schemas.v2.player_stats import MatchRef, PlayerRef


def compare_odds(rows: Iterable[OddsRow], current: CurrentModel) -> list[OddsComparison]:
    """The model's side of every bet on offer, at the site where it pays best. Best first.
    Questionable players are left out."""
    by_bet = defaultdict(list)
    for row in rows:
        by_bet[row.odds.game_id, row.odds.player_id, row.odds.stat].append(row)

    comparisons = []
    for (game_id, player_id, _), group in by_bet.items():
        injured = {absence.player_id for absence, _ in current.absences.get(game_id, [])}
        if player_id is not None and player_id in injured:
            continue
        best = max(_bets(group, current), key=lambda bet: bet.cautious_value_per_100)
        comparisons.append(OddsComparison(bet=best, sites=_sites(group)))
    return sorted(comparisons, key=lambda item: _order(item.bet))


def pick_value_bets(comparisons: list[OddsComparison], limit: int) -> list[ValueBet]:
    """The best bets, with each game's winner and each player at most once."""
    chosen = {}
    for item in comparisons:
        bet = item.bet
        if bet.verdict != "skip":
            chosen.setdefault((bet.match.id, bet.player and bet.player.id), bet)
    return list(chosen.values())[:limit]


def _order(bet: ValueBet) -> tuple[bool, float]:
    return bet.verdict != "strong", -bet.cautious_value_per_100


def _sites(rows: list[OddsRow]) -> list[SiteOdds]:
    sites = defaultdict(dict)
    for row in rows:
        sites[row.odds.bookmaker, row.odds.line][row.odds.side] = row.odds.american_odds
    return [
        SiteOdds(
            bookmaker=bookmaker,
            line=line,
            over_odds=odds.get("over"),
            under_odds=odds.get("under"),
            home_odds=odds.get("home"),
            away_odds=odds.get("away"),
        )
        for (bookmaker, line), odds in sorted(
            sites.items(), key=lambda item: (item[0][1] or 0, item[0][0])
        )
    ]


def _bets(rows: list[OddsRow], current: CurrentModel) -> list[ValueBet]:
    """The best price for each side of each line."""
    by_line = defaultdict(list)
    for row in rows:
        by_line[row.odds.stat, row.odds.line].append(row)
    bets = []
    for offers in by_line.values():
        market = market_chances(
            Quote(row.odds.bookmaker, row.odds.side, row.odds.american_odds) for row in offers
        )
        best_price = {}
        for row in offers:
            side = row.odds.side
            if side not in best_price or row.odds.american_odds > (
                best_price[side].odds.american_odds
            ):
                best_price[side] = row
        for side, row in best_price.items():
            chance, tie = _chance(row.odds, row.projection, row, current)
            bets.append(_present(row, chance, tie, market.get(side)))
    return bets


def _chance(
    odds: BettingOdds, projection: StatProjection | None, row: OddsRow, current: CurrentModel
) -> tuple[float, float]:
    """The model's chance of winning the bet, and of getting the money back."""
    if projection is None:
        prediction = present_predicted_match(row.game, current).prediction
        home = prediction.home_win_probability
        return (home if odds.side == "home" else 1 - home), 0
    chances = line_chances(Stat(projection.stat), projection.projection, odds.line)
    return (chances.over if odds.side == "over" else chances.under), chances.tie


def _present(row: OddsRow, chance: float, tie: float, market: MarketChance | None) -> ValueBet:
    odds, game = row.odds, row.game
    if row.projection is None:
        is_home = odds.side == "home"
    else:
        is_home = row.projection.team_id == game.home_team_id
    value = bet_value(chance, tie, odds.american_odds)
    cautious = bet_value(max(chance - CUSHION, 0), tie, odds.american_odds)
    market_value = None
    if market is not None and market.bookmakers >= MIN_BOOKMAKERS:
        # Their chance ignores ties, so it only covers bets that aren't refunded.
        market_value = bet_value(market.chance * (1 - tie), tie, odds.american_odds)
    return ValueBet(
        match=MatchRef(id=game.id, game_date=game.date, starts_at=game.start_time),
        player=PlayerRef(id=odds.player_id, name=row.player_name) if odds.player_id else None,
        team=team_ref(game.home_team if is_home else game.away_team),
        opponent=team_ref(game.away_team if is_home else game.home_team),
        is_home=is_home,
        stat=odds.stat,
        pick="win" if odds.player_id is None else odds.side,
        line=odds.line,
        american_odds=odds.american_odds,
        bookmaker=odds.bookmaker,
        updated_at=odds.updated_at,
        chance=round(chance, 4),
        tie_probability=round(tie, 4),
        market_chance=None if market is None else round(market.chance, 4),
        value_per_100=round(value, 2),
        cautious_value_per_100=round(cautious, 2),
        market_value_per_100=None if market_value is None else round(market_value, 2),
        verdict=verdict(value, cautious, market_value),
    )
