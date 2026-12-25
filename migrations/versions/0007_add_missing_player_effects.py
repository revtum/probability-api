"""Store what's needed to redo projections when a player is ruled out.

Every projection is worked out again after each load, so old ones are removed instead of
being given made-up values.
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DELETE FROM stat_projections")
    with op.batch_alter_table("stat_projections") as table:
        table.add_column(sa.Column("minutes_effect", sa.Double(), nullable=False))
        table.add_column(sa.Column("share_effect", sa.Double(), nullable=False))
    op.create_table(
        "player_shares",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("stat", sa.String(length=30), nullable=False),
        sa.Column("miss_chance", sa.Double(), nullable=False),
        sa.Column("usual_minutes", sa.Double(), nullable=False),
        sa.Column("minutes_share", sa.Double(), nullable=False),
        sa.Column("stat_share", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_player_shares"),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], name="fk_player_shares_game_id"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], name="fk_player_shares_team_id"),
        sa.ForeignKeyConstraint(
            ["player_id"], ["players.id"], name="fk_player_shares_player_id"
        ),
        sa.UniqueConstraint(
            "game_id", "player_id", "stat", name="uq_player_shares_game_id_player_id_stat"
        ),
    )


def downgrade() -> None:
    op.drop_table("player_shares")
    with op.batch_alter_table("stat_projections") as table:
        table.drop_column("share_effect")
        table.drop_column("minutes_effect")
