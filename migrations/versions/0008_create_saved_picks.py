"""Create tables for saved picks, and for who may play in upcoming games."""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lineup_players",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("usual_minutes", sa.Double(), nullable=False),
        sa.Column("rating", sa.Double(), nullable=False),
        sa.Column("is_expected", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_lineup_players"),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], name="fk_lineup_players_game_id"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], name="fk_lineup_players_team_id"),
        sa.ForeignKeyConstraint(
            ["player_id"], ["players.id"], name="fk_lineup_players_player_id"
        ),
        sa.UniqueConstraint(
            "game_id", "player_id", name="uq_lineup_players_game_id_player_id"
        ),
    )
    op.create_table(
        "saved_picks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=True),
        sa.Column("stat", sa.String(length=30), nullable=True),
        sa.Column("side", sa.String(length=5), nullable=False),
        sa.Column("line", sa.Double(), nullable=True),
        sa.Column("american_odds", sa.Integer(), nullable=True),
        sa.Column("chance", sa.Double(), nullable=False),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_saved_picks"),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], name="fk_saved_picks_game_id"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], name="fk_saved_picks_team_id"),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], name="fk_saved_picks_player_id"),
    )


def downgrade() -> None:
    op.drop_table("saved_picks")
    op.drop_table("lineup_players")
