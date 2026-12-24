"""Every database read the API needs."""

import datetime as dt

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased, joinedload

from app.calculations.elo import FinishedGame
from app.calculations.team_stats import GameResult
from app.database.models import Absence, Game, Lineup, Player, Team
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


def list_finished_games(session: Session) -> list[FinishedGame]:
    """Every finished game, oldest first, in the form the rating model uses."""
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
