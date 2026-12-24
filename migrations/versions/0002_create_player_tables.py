"""Create the tables for players, their stats, injuries and lineups."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

STATS = (
    "minutes",
    "points",
    "field_goals_made",
    "field_goals_attempted",
    "free_throws_made",
    "free_throws_attempted",
    "offensive_rebounds",
    "defensive_rebounds",
    "assists",
    "steals",
    "blocks",
    "turnovers",
    "fouls",
    "plus_minus",
)


def _link(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([column], [f"{target}.id"], name=f"fk_{table}_{column}")


def upgrade() -> None:
    op.create_table(
        "players",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("provider_id", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_players"),
        sa.UniqueConstraint(
            "provider", "provider_id", name="uq_players_provider_provider_id"
        ),
    )
    op.create_table(
        "player_games",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        *(sa.Column(name, sa.Integer(), nullable=False) for name in STATS),
        sa.PrimaryKeyConstraint("id", name="pk_player_games"),
        sa.UniqueConstraint("game_id", "player_id", name="uq_player_games_game_id_player_id"),
        _link("player_games", "game_id", "games"),
        _link("player_games", "team_id", "teams"),
        _link("player_games", "player_id", "players"),
    )
    op.create_index("ix_player_games_player_id", "player_games", ["player_id"])
    op.create_table(
        "injury_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("reason", sa.String(100)),
        sa.Column("return_date", sa.Date()),
        sa.PrimaryKeyConstraint("id", name="pk_injury_reports"),
        sa.UniqueConstraint("date", "player_id", name="uq_injury_reports_date_player_id"),
        _link("injury_reports", "player_id", "players"),
    )
    op.create_index("ix_injury_reports_player_id", "injury_reports", ["player_id"])
    op.create_table(
        "lineups",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("change_before", sa.Double()),
        sa.Column("change_played", sa.Double()),
        sa.PrimaryKeyConstraint("id", name="pk_lineups"),
        sa.UniqueConstraint("game_id", "team_id", name="uq_lineups_game_id_team_id"),
        _link("lineups", "game_id", "games"),
        _link("lineups", "team_id", "teams"),
    )
    op.create_table(
        "absences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("reason", sa.String(100)),
        sa.Column("usual_minutes", sa.Double(), nullable=False),
        sa.Column("report_date", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_absences"),
        sa.UniqueConstraint("game_id", "player_id", name="uq_absences_game_id_player_id"),
        _link("absences", "game_id", "games"),
        _link("absences", "team_id", "teams"),
        _link("absences", "player_id", "players"),
    )


def downgrade() -> None:
    for table in ("absences", "lineups", "injury_reports", "player_games", "players"):
        op.drop_table(table)
