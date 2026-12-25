"""Database tables, written as classes. Each object is one row."""

import datetime as dt

from sqlalchemy import DateTime, ForeignKey, Index, MetaData, String, UniqueConstraint, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    # Predictable names for indexes and constraints keep migrations simple.
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
        }
    )


class Team(Base):
    __tablename__ = "teams"
    __table_args__ = (UniqueConstraint("provider", "provider_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(50))
    provider_id: Mapped[str] = mapped_column(String(50))
    full_name: Mapped[str] = mapped_column(String(100))
    city: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(100))
    abbreviation: Mapped[str] = mapped_column(String(10))
    conference: Mapped[str | None] = mapped_column(String(50))
    division: Mapped[str | None] = mapped_column(String(50))
    fetched_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class Game(Base):
    __tablename__ = "games"
    __table_args__ = (UniqueConstraint("provider", "provider_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(50))
    provider_id: Mapped[str] = mapped_column(String(50))
    # The year the season started: 2024 means 2024-25.
    season: Mapped[int] = mapped_column(index=True)
    season_type: Mapped[str] = mapped_column(String(20))
    date: Mapped[dt.date] = mapped_column(index=True)
    start_time: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20))
    home_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)
    away_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)
    # Empty until the game is final.
    home_score: Mapped[int | None]
    away_score: Mapped[int | None]
    fetched_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))

    home_team: Mapped[Team] = relationship(foreign_keys=[home_team_id])
    away_team: Mapped[Team] = relationship(foreign_keys=[away_team_id])


class Player(Base):
    __tablename__ = "players"
    __table_args__ = (UniqueConstraint("provider", "provider_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(50))
    provider_id: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(100))


class PlayerGame(Base):
    """One player's stats in one game. Players who didn't play have no row."""

    __tablename__ = "player_games"
    __table_args__ = (UniqueConstraint("game_id", "player_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    minutes: Mapped[int]
    points: Mapped[int]
    field_goals_made: Mapped[int]
    field_goals_attempted: Mapped[int]
    free_throws_made: Mapped[int]
    free_throws_attempted: Mapped[int]
    offensive_rebounds: Mapped[int]
    defensive_rebounds: Mapped[int]
    assists: Mapped[int]
    steals: Mapped[int]
    blocks: Mapped[int]
    turnovers: Mapped[int]
    fouls: Mapped[int]
    plus_minus: Mapped[int]


class InjuryReport(Base):
    """One player on one morning's injury report."""

    __tablename__ = "injury_reports"
    __table_args__ = (UniqueConstraint("date", "player_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[dt.date]
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    # "out" or "questionable".
    status: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str | None] = mapped_column(String(100))
    return_date: Mapped[dt.date | None]


class Lineup(Base):
    """How a team's lineup compares with its usual one. Worked out after each load, so
    requests stay fast."""

    __tablename__ = "lineups"
    __table_args__ = (UniqueConstraint("game_id", "team_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    # Empty if not known. See LineupChange in app/calculations/lineups.py.
    change_before: Mapped[float | None]
    change_played: Mapped[float | None]


class Absence(Base):
    """A player who is out or questionable for a scheduled game."""

    __tablename__ = "absences"
    __table_args__ = (UniqueConstraint("game_id", "player_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    status: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str | None] = mapped_column(String(100))
    usual_minutes: Mapped[float]
    report_date: Mapped[dt.date]


class StatProjection(Base):
    """What a player was expected to get in one stat, using only earlier games. Kept for
    upcoming games and for past games in seasons not used to choose the settings."""

    __tablename__ = "stat_projections"
    __table_args__ = (
        UniqueConstraint("game_id", "player_id", "stat"),
        # Only a few rows have a rank, so these make finding them quick.
        *(
            Index(
                f"ix_stat_projections_{column}",
                column,
                postgresql_where=text(f"{column} IS NOT NULL"),
                sqlite_where=text(f"{column} IS NOT NULL"),
            )
            for column in ("best_bet_rank", "popular_bet_rank")
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    stat: Mapped[str] = mapped_column(String(30), index=True)
    projection: Mapped[float]
    season_average: Mapped[float]
    season_games: Mapped[int]
    # The line shown first, just above the season average, and the chance of beating it.
    line: Mapped[float]
    over_probability: Mapped[float]
    # How the projection's logarithm changes when all of the team's minutes, or all of this
    # stat, go missing. Used when somebody is marked as out.
    minutes_effect: Mapped[float]
    share_effect: Mapped[float]
    # 1 for the day's most useful pick, and None if it isn't one of them.
    best_bet_rank: Mapped[int | None]
    # The same, counting only the bets that most sportsbooks offer.
    popular_bet_rank: Mapped[int | None]
    # Why the projection differs from the season average. Each effect is a change to the
    # projection's logarithm. Only kept for upcoming games.
    opponent_effect: Mapped[float | None]
    home_effect: Mapped[float | None]
    rest_effect: Mapped[float | None]
    teammates_effect: Mapped[float | None]
    recent_minutes: Mapped[float | None]
    season_minutes: Mapped[float | None]
    # Copied here so past projections are quick to check. None until the game is finished.
    actual: Mapped[int | None]


class StatRecord(Base):
    """How one stat's past projections turned out, for one season and group of confidence.
    Added up after each load, because there are hundreds of thousands of projections."""

    __tablename__ = "stat_records"
    __table_args__ = (UniqueConstraint("season", "stat", "group"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    season: Mapped[int]
    stat: Mapped[str] = mapped_column(String(30))
    # 0 for 50-60%, 1 for 60-70% and so on.
    group: Mapped[int]
    picks: Mapped[int]
    correct: Mapped[int]
    went_over: Mapped[int]
    total_confidence: Mapped[float]
    total_miss: Mapped[float]
    total_average_miss: Mapped[float]


class PlayerShare(Base):
    """What a regular usually brings to their team, for one upcoming game and one stat."""

    __tablename__ = "player_shares"
    __table_args__ = (UniqueConstraint("game_id", "player_id", "stat"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    stat: Mapped[str] = mapped_column(String(30))
    # The chance of missing the game that projections already include.
    miss_chance: Mapped[float]
    usual_minutes: Mapped[float]
    # Shares of the team's minutes and of its total for the stat, 0 to 1.
    minutes_share: Mapped[float]
    stat_share: Mapped[float]


class LineupPlayer(Base):
    """Someone on a team's roster before an upcoming game. Used to redo the win chance when
    somebody is marked as out or playing."""

    __tablename__ = "lineup_players"
    __table_args__ = (UniqueConstraint("game_id", "player_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    usual_minutes: Mapped[float]
    # Impact per minute compared with the league average.
    rating: Mapped[float]
    # Whether the win chance already counts on them.
    is_expected: Mapped[bool]


class SavedPick(Base):
    """A pick the user wrote down before the game. Unlike the other tables, this can't be
    loaded again, so updates never touch it."""

    __tablename__ = "saved_picks"

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    # The player's team, or the team picked to win.
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    # These three are None for picks on who wins.
    player_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"))
    stat: Mapped[str | None] = mapped_column(String(30))
    line: Mapped[float | None]
    # "win", "over" or "under".
    side: Mapped[str] = mapped_column(String(5))
    american_odds: Mapped[int | None]
    # The model's chance when the pick was saved.
    chance: Mapped[float]
    saved_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class BettingOdds(Base):
    """One side of one bet at one sportsbook. Only the newest odds are kept."""

    __tablename__ = "betting_odds"

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"), index=True)
    # These three are None for bets on who wins.
    player_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"))
    stat: Mapped[str | None] = mapped_column(String(30))
    line: Mapped[float | None]
    # "home" or "away", or "over" or "under".
    side: Mapped[str] = mapped_column(String(5))
    american_odds: Mapped[int]
    bookmaker: Mapped[str] = mapped_column(String(100))
    # When the sportsbook last changed them, and when they were loaded.
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
