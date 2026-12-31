"""Every database read the API needs."""

import datetime as dt
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import and_, case, delete, func, insert, or_, select, text
from sqlalchemy.orm import Session, aliased, joinedload

from app.calculations.elo import FinishedGame
from app.calculations.team_stats import GameResult
from app.database.models import (
    Absence,
    BettingOdds,
    Game,
    InjuryReport,
    Lineup,
    LineupPlayer,
    Player,
    PlayerGame,
    PlayerShare,
    SavedPick,
    StatProjection,
    StatRecord,
    Team,
)
from app.providers.base import FINAL, SCHEDULED, SeasonType


def list_teams(session: Session) -> list[Team]:
    return list(session.scalars(select(Team).order_by(Team.full_name)))


def get_team(session: Session, team_id: int) -> Team | None:
    return session.get(Team, team_id)


def list_games(
    session: Session,
    *,
    season: int | None,
    season_type: SeasonType | None,
    date: dt.date | None,
    team_id: int | None,
    limit: int,
    offset: int,
) -> tuple[int, list[Game]]:
    """Return how many games match, and one page of them in date order."""
    filters = []
    if season is not None:
        filters.append(Game.season == season)
    if season_type is not None:
        filters.append(Game.season_type == season_type)
    if date is not None:
        filters.append(Game.date == date)
    if team_id is not None:
        filters.append(or_(Game.home_team_id == team_id, Game.away_team_id == team_id))

    total = session.scalar(select(func.count()).select_from(Game).where(*filters)) or 0
    games = session.scalars(
        select(Game)
        .where(*filters)
        .options(joinedload(Game.home_team), joinedload(Game.away_team))
        .order_by(Game.date, Game.id)
        .limit(limit)
        .offset(offset)
    )
    return total, list(games)


def list_team_scores(
    session: Session, team_id: int, season: int, season_type: SeasonType
) -> list[tuple[int, int]]:
    """Return (team's points, opponent's points) for each finished game."""
    rows = session.execute(
        select(Game.home_team_id, Game.home_score, Game.away_score).where(
            Game.season == season,
            Game.season_type == season_type,
            Game.status == FINAL,
            or_(Game.home_team_id == team_id, Game.away_team_id == team_id),
        )
    )
    return [
        (home_score, away_score) if home_id == team_id else (away_score, home_score)
        for home_id, home_score, away_score in rows
    ]


def lineup_edges(session: Session) -> dict[int, tuple[float, float]]:
    """How much the home lineup's change beats the away lineup's, for each game: first
    from what was known before the game, then from who played. Not known counts as 0."""
    home, away = aliased(Lineup), aliased(Lineup)
    rows = session.execute(
        select(
            Game.id,
            home.change_before,
            away.change_before,
            home.change_played,
            away.change_played,
        )
        .join(home, (home.game_id == Game.id) & (home.team_id == Game.home_team_id))
        .join(away, (away.game_id == Game.id) & (away.team_id == Game.away_team_id))
    )
    return {
        game_id: ((home_before or 0) - (away_before or 0), (home_played or 0) - (away_played or 0))
        for game_id, home_before, away_before, home_played, away_played in rows
    }


def next_lineup_changes(session: Session) -> dict[int, float]:
    """Each team's lineup change for its next scheduled game."""
    rows = session.execute(
        select(Lineup.team_id, Lineup.change_before)
        .join(Game, Game.id == Lineup.game_id)
        .where(Game.status == SCHEDULED)
        .order_by(Game.date.desc(), Game.id.desc())
    )
    # Later rows replace earlier ones, so the soonest game wins.
    return {team_id: change or 0 for team_id, change in rows}


def list_absences(session: Session) -> dict[int, list[tuple[Absence, str]]]:
    """Injured players and their names for each upcoming game, most-used players first."""
    rows = session.execute(
        select(Absence, Player.name)
        .join(Player, Player.id == Absence.player_id)
        .order_by(Absence.usual_minutes.desc(), Player.name)
    )
    result: dict[int, list[tuple[Absence, str]]] = {}
    for absence, name in rows:
        result.setdefault(absence.game_id, []).append((absence, name))
    return result


def list_finished_games(
    session: Session, edges: dict[int, tuple[float, float]] | None = None
) -> list[FinishedGame]:
    """Every finished game, oldest first, in the form the rating model uses. Pass edges if
    you already have the result of lineup_edges."""
    if edges is None:
        edges = lineup_edges(session)
    rows = session.execute(
        select(
            Game.season,
            Game.home_team_id,
            Game.away_team_id,
            Game.home_score,
            Game.away_score,
            Game.season_type,
            Game.id,
        )
        .where(Game.status == FINAL)
        .order_by(Game.date, Game.id)
    )
    # NBA Cup finals are played on a neutral court, so nobody gets home advantage.
    return [
        FinishedGame(
            season,
            home,
            away,
            home_score,
            away_score,
            kind == SeasonType.CUP,
            game_id,
            *edges.get(game_id, (0, 0)),
        )
        for season, home, away, home_score, away_score, kind, game_id in rows
    ]


def latest_finished_date(session: Session) -> dt.date | None:
    return session.scalar(select(func.max(Game.date)).where(Game.status == FINAL))


def list_scheduled_games(session: Session, start: dt.date, limit: int) -> list[Game]:
    return list(
        session.scalars(
            select(Game)
            .where(Game.status == SCHEDULED, Game.date >= start)
            .options(joinedload(Game.home_team), joinedload(Game.away_team))
            .order_by(Game.date, Game.start_time, Game.id)
            .limit(limit)
        )
    )


def search_games(
    session: Session,
    *,
    limit: int,
    offset: int = 0,
    newest_first: bool = False,
    season: int | None = None,
    season_type: SeasonType | None = None,
    statuses: set[str] | None = None,
    excluded_statuses: set[str] | None = None,
    team_ids: set[int] | None = None,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
) -> tuple[int, list[Game]]:
    """Return how many games match every filter, and one page of them.

    With two team_ids, only games between those two teams match.
    """
    filters = []
    if season is not None:
        filters.append(Game.season == season)
    if season_type is not None:
        filters.append(Game.season_type == season_type)
    if statuses is not None:
        filters.append(Game.status.in_(statuses))
    if excluded_statuses is not None:
        filters.append(Game.status.not_in(excluded_statuses))
    for team_id in team_ids or ():
        filters.append(or_(Game.home_team_id == team_id, Game.away_team_id == team_id))
    if date_from is not None:
        filters.append(Game.date >= date_from)
    if date_to is not None:
        filters.append(Game.date <= date_to)

    order = [Game.date, Game.start_time.asc().nulls_last(), Game.id]
    if newest_first:
        order = [Game.date.desc(), Game.start_time.desc().nulls_last(), Game.id.desc()]
    total = session.scalar(select(func.count()).select_from(Game).where(*filters)) or 0
    games = session.scalars(
        select(Game)
        .where(*filters)
        .options(joinedload(Game.home_team), joinedload(Game.away_team))
        .order_by(*order)
        .limit(limit)
        .offset(offset)
    )
    return total, list(games)


def get_games(session: Session, game_ids: list[int]) -> list[Game]:
    """Return these games in the order given."""
    games = session.scalars(
        select(Game)
        .where(Game.id.in_(game_ids))
        .options(joinedload(Game.home_team), joinedload(Game.away_team))
    )
    by_id = {game.id: game for game in games}
    return [by_id[game_id] for game_id in game_ids]


def get_game(session: Session, game_id: int) -> Game | None:
    return session.get(
        Game, game_id, options=[joinedload(Game.home_team), joinedload(Game.away_team)]
    )


def list_results(session: Session, season: int, season_type: SeasonType) -> list[GameResult]:
    """Finished games of one season, oldest first."""
    rows = session.execute(
        select(
            Game.id,
            Game.date,
            Game.home_team_id,
            Game.away_team_id,
            Game.home_score,
            Game.away_score,
        )
        .where(
            Game.season == season, Game.season_type == season_type, Game.status == FINAL
        )
        .order_by(Game.date, Game.id)
    )
    return [GameResult(*row) for row in rows]


def latest_season_with_results(session: Session) -> int | None:
    return session.scalar(select(func.max(Game.season)).where(Game.status == FINAL))


def last_updated(session: Session) -> dt.datetime | None:
    return session.scalar(select(func.max(Game.fetched_at)))


def model_data_version(session: Session) -> tuple:
    """Changes whenever the data behind the win model is loaded again, and takes about a
    millisecond to read. Loading games gives them a new fetched_at. Loading players writes
    every lineup and absence again, with new ids."""
    return tuple(
        session.execute(
            select(
                select(func.max(Game.fetched_at)).scalar_subquery(),
                select(func.count()).select_from(Game).scalar_subquery(),
                select(func.max(Lineup.id)).scalar_subquery(),
                select(func.max(Absence.id)).scalar_subquery(),
            )
        ).one()
    )


@dataclass(frozen=True)
class StatRow:
    projection: StatProjection
    player_name: str
    game: Game
    is_questionable: bool


# The columns of stat_records that can be added together.
RECORD_TOTALS = (
    "picks",
    "correct",
    "went_over",
    "total_confidence",
    "total_miss",
    "total_average_miss",
)


@dataclass(frozen=True)
class StatResults:
    """How one stat's past picks turned out, for one group of confidence."""

    stat: str
    # 0 for 50-60%, 1 for 60-70% and so on.
    group: int
    picks: int
    correct: int
    went_over: int
    total_confidence: float
    total_miss: float
    total_average_miss: float


def search_stats(
    session: Session,
    *,
    finished: bool,
    limit: int,
    offset: int = 0,
    sort: str = "startsAt",
    stat: str | None = None,
    season: int | None = None,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    team_id: int | None = None,
    match_id: int | None = None,
    player: str | None = None,
    correct: bool | None = None,
    min_confidence: float = 0.5,
    best_bets: Literal["all", "popular"] | None = None,
) -> tuple[int, list[StatRow]]:
    """Stat projections that match every filter: how many, and one page of them."""
    row = StatProjection
    query = (
        select(row, Player.name, Game, Absence.id)
        .join(Player, Player.id == row.player_id)
        .join(Game, Game.id == row.game_id)
        .outerjoin(
            Absence, (Absence.game_id == row.game_id) & (Absence.player_id == row.player_id)
        )
        .where(row.actual.is_not(None) if finished else Game.status == SCHEDULED)
    )
    rank = row.popular_bet_rank if best_bets == "popular" else row.best_bet_rank
    if best_bets is not None:
        query = query.where(rank.is_not(None))
    if stat is not None:
        query = query.where(row.stat == stat)
    if season is not None:
        query = query.where(Game.season == season)
    if date_from is not None:
        query = query.where(Game.date >= date_from)
    if date_to is not None:
        query = query.where(Game.date <= date_to)
    if team_id is not None:
        query = query.where(row.team_id == team_id)
    if match_id is not None:
        query = query.where(row.game_id == match_id)
    if player:
        query = query.where(Player.name.icontains(player, autoescape=True))
    if correct is not None:
        query = query.where(_was_correct() if correct else ~_was_correct())
    if min_confidence > 0.5:
        query = query.where(_confidence() >= min_confidence)

    order = {
        "startsAt": (Game.date, Game.start_time, row.game_id, row.projection.desc()),
        "-startsAt": (Game.date.desc(), row.game_id.desc(), row.projection.desc()),
        "-confidence": (_confidence().desc(),),
        "-projection": (row.projection.desc(),),
        "bestBetRank": (Game.date, rank),
    }[sort]
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    found = session.execute(
        query.options(joinedload(Game.home_team), joinedload(Game.away_team))
        .order_by(*order, row.id)
        .limit(limit)
        .offset(offset)
    )
    return total, [
        StatRow(projection, name, game, absence is not None)
        for projection, name, game, absence in found
    ]


@dataclass(frozen=True)
class SavedPickRow:
    pick: SavedPick
    game: Game
    player_name: str | None
    # None if the player didn't play, or the game isn't finished.
    box_score: PlayerGame | None
    has_player_stats: bool


def has_started(game: Game, now: dt.datetime) -> bool:
    if game.start_time is None:
        return False
    start = game.start_time
    # SQLite forgets the time zone, which is always UTC.
    return (start if start.tzinfo else start.replace(tzinfo=dt.UTC)) <= now


def scheduled_dates(
    session: Session, first: dt.date, last: dt.date, now: dt.datetime
) -> list[dt.date]:
    """Days with games that haven't started."""
    games = session.scalars(
        select(Game).where(Game.status == SCHEDULED, Game.date.between(first, last))
    )
    return sorted({game.date for game in games if not has_started(game, now)})


def scheduled_game_ids(session: Session, date: dt.date) -> list[int]:
    return list(
        session.scalars(select(Game.id).where(Game.status == SCHEDULED, Game.date == date))
    )


@dataclass(frozen=True)
class OddsRow:
    odds: BettingOdds
    game: Game
    # None for bets on who wins.
    projection: StatProjection | None
    player_name: str | None


def list_odds(session: Session, date: dt.date) -> list[OddsRow]:
    """Sportsbook odds for a day's scheduled games. Player odds need a projection."""
    row, projection = BettingOdds, StatProjection
    found = session.execute(
        select(row, Game, projection, Player.name)
        .join(Game, Game.id == row.game_id)
        .outerjoin(Player, Player.id == row.player_id)
        .outerjoin(
            projection,
            (projection.game_id == row.game_id)
            & (projection.player_id == row.player_id)
            & (projection.stat == row.stat),
        )
        .options(joinedload(Game.home_team), joinedload(Game.away_team))
        .where(
            Game.status == SCHEDULED,
            Game.date == date,
            or_(row.player_id.is_(None), projection.id.is_not(None)),
        )
        .order_by(row.id)
    )
    return [OddsRow(*item) for item in found]


def best_bets_record(session: Session, kind: str) -> tuple[int, int, float]:
    """How many past best bets there were, how many were right, and the average chance."""
    row = StatProjection
    rank = row.popular_bet_rank if kind == "popular" else row.best_bet_rank
    picks, correct, confidence = session.execute(
        select(
            func.count(),
            func.sum(case((_was_correct(), 1), else_=0)),
            func.avg(_confidence()),
        ).where(rank.is_not(None), row.actual.is_not(None))
    ).one()
    return picks, correct or 0, confidence or 0


def recent_box_scores(session: Session, player_ids: set[int]) -> dict[int, list[PlayerGame]]:
    """Each player's last 10 games, newest first."""
    position = (
        func.row_number()
        .over(partition_by=PlayerGame.player_id, order_by=(Game.date.desc(), Game.id.desc()))
        .label("position")
    )
    ranked = (
        select(PlayerGame.id, position)
        .join(Game, Game.id == PlayerGame.game_id)
        .where(PlayerGame.player_id.in_(player_ids))
        .subquery()
    )
    rows = session.scalars(
        select(PlayerGame)
        .join(ranked, ranked.c.id == PlayerGame.id)
        .where(ranked.c.position <= 10)
        .order_by(ranked.c.position)
    )
    result = defaultdict(list)
    for row in rows:
        result[row.player_id].append(row)
    return result


def list_shares(session: Session, game_ids: set[int]) -> list[tuple[PlayerShare, str]]:
    """What each regular brings to the teams in upcoming games, with their names."""
    rows = session.execute(
        select(PlayerShare, Player.name)
        .join(Player, Player.id == PlayerShare.player_id)
        .where(PlayerShare.game_id.in_(game_ids))
        .order_by(PlayerShare.id)
    )
    return [(share, name) for share, name in rows]


def list_lineup_players(session: Session, game_ids: set[int]) -> list[LineupPlayer]:
    return list(
        session.scalars(select(LineupPlayer).where(LineupPlayer.game_id.in_(game_ids)))
    )


def newest_injury_report(session: Session) -> dt.date | None:
    return session.scalar(select(func.max(InjuryReport.date)))


def get_projection(
    session: Session, game_id: int, player_id: int, stat: str
) -> StatProjection | None:
    return session.scalar(
        select(StatProjection).where(
            StatProjection.game_id == game_id,
            StatProjection.player_id == player_id,
            StatProjection.stat == stat,
        )
    )


def stat_seasons(session: Session) -> list[int]:
    """Seasons with finished games that have projections."""
    return list(
        session.scalars(select(StatRecord.season).distinct().order_by(StatRecord.season))
    )


def list_stat_results(session: Session, season: int | None) -> list[StatResults]:
    row = StatRecord
    totals = (getattr(row, name) for name in RECORD_TOTALS)
    query = (
        select(row.stat, row.group, *(func.sum(total) for total in totals))
        .group_by(row.stat, row.group)
        .order_by(row.stat, row.group)
    )
    if season is not None:
        query = query.where(row.season == season)
    return [StatResults(*result) for result in session.execute(query)]


def store_stat_records(session: Session) -> None:
    """Add up how past projections did, and replace the stored totals."""
    row = StatProjection
    confidence = _confidence()
    group = case(*((confidence < 0.6 + 0.1 * n, n) for n in range(4)), else_=4)
    totals = (
        select(
            Game.season,
            row.stat,
            group,
            func.count(),
            func.sum(case((_was_correct(), 1), else_=0)),
            func.sum(case((row.actual > row.line, 1), else_=0)),
            func.sum(confidence),
            func.sum(func.abs(row.actual - row.projection)),
            func.sum(func.abs(row.actual - row.season_average)),
        )
        .join(Game, Game.id == row.game_id)
        .where(row.actual.is_not(None))
        # By position, because databases don't see that the two expressions are the same.
        .group_by(Game.season, row.stat, text("3"))
    )
    session.execute(delete(StatRecord))
    session.execute(
        insert(StatRecord).from_select(["season", "stat", "group", *RECORD_TOTALS], totals)
    )


def _confidence():
    chance = StatProjection.over_probability
    return case((chance >= 0.5, chance), else_=1 - chance)


def _was_correct():
    row = StatProjection
    return or_(
        and_(row.over_probability >= 0.5, row.actual > row.line),
        and_(row.over_probability < 0.5, row.actual < row.line),
    )
