"""Replace the points projections with projections for every stat.

Nothing is lost: python -m app.sync.players works the projections out again.
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("points_projections")
    op.create_table(
        "stat_projections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("stat", sa.String(length=30), nullable=False),
        sa.Column("projection", sa.Double(), nullable=False),
        sa.Column("season_average", sa.Double(), nullable=False),
        sa.Column("season_games", sa.Integer(), nullable=False),
        sa.Column("line", sa.Double(), nullable=False),
        sa.Column("over_probability", sa.Double(), nullable=False),
        sa.Column("actual", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_stat_projections"),
        sa.UniqueConstraint(
            "game_id",
            "player_id",
            "stat",
            name="uq_stat_projections_game_id_player_id_stat",
        ),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"], name="fk_stat_projections_game_id"
        ),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_stat_projections_team_id"
        ),
        sa.ForeignKeyConstraint(
            ["player_id"], ["players.id"], name="fk_stat_projections_player_id"
        ),
    )
    op.create_index(
        "ix_stat_projections_player_id", "stat_projections", ["player_id"]
    )
    op.create_index("ix_stat_projections_stat", "stat_projections", ["stat"])


def downgrade() -> None:
    op.drop_table("stat_projections")
    op.create_table(
        "points_projections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("projected_points", sa.Double(), nullable=False),
        sa.Column("season_average", sa.Double(), nullable=False),
        sa.Column("season_games", sa.Integer(), nullable=False),
        sa.Column("line", sa.Double(), nullable=False),
        sa.Column("over_probability", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_points_projections"),
        sa.UniqueConstraint(
            "game_id", "player_id", name="uq_points_projections_game_id_player_id"
        ),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"], name="fk_points_projections_game_id"
        ),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name="fk_points_projections_team_id"
        ),
        sa.ForeignKeyConstraint(
            ["player_id"], ["players.id"], name="fk_points_projections_player_id"
        ),
    )
    op.create_index(
        "ix_points_projections_player_id", "points_projections", ["player_id"]
    )
