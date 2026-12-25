"""Store how past projections did, so pages don't add up every row each time.

The table is empty until the next update works the projections out again.
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

RANKS = ("best_bet_rank", "popular_bet_rank")


def upgrade() -> None:
    op.create_table(
        "stat_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("stat", sa.String(length=30), nullable=False),
        sa.Column("group", sa.Integer(), nullable=False),
        sa.Column("picks", sa.Integer(), nullable=False),
        sa.Column("correct", sa.Integer(), nullable=False),
        sa.Column("went_over", sa.Integer(), nullable=False),
        sa.Column("total_confidence", sa.Double(), nullable=False),
        sa.Column("total_miss", sa.Double(), nullable=False),
        sa.Column("total_average_miss", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_stat_records"),
        sa.UniqueConstraint(
            "season", "stat", "group", name="uq_stat_records_season_stat_group"
        ),
    )
    for column in RANKS:
        has_rank = sa.text(f"{column} IS NOT NULL")
        op.create_index(
            f"ix_stat_projections_{column}",
            "stat_projections",
            [column],
            postgresql_where=has_rank,
            sqlite_where=has_rank,
        )


def downgrade() -> None:
    for column in RANKS:
        op.drop_index(f"ix_stat_projections_{column}", table_name="stat_projections")
    op.drop_table("stat_records")
