"""Create the table for sportsbook odds."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "betting_odds",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=True),
        sa.Column("stat", sa.String(length=30), nullable=True),
        sa.Column("side", sa.String(length=5), nullable=False),
        sa.Column("line", sa.Double(), nullable=True),
        sa.Column("american_odds", sa.Integer(), nullable=False),
        sa.Column("bookmaker", sa.String(length=100), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_betting_odds"),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], name="fk_betting_odds_game_id"),
        sa.ForeignKeyConstraint(
            ["player_id"], ["players.id"], name="fk_betting_odds_player_id"
        ),
    )
    op.create_index("ix_betting_odds_game_id", "betting_odds", ["game_id"])


def downgrade() -> None:
    op.drop_table("betting_odds")
