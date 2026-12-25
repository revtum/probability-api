"""Store why each upcoming projection differs from the player's average, and rank popular
bets separately.

The new columns are empty until the next update works the projections out again.
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

EFFECTS = (
    "opponent_effect",
    "home_effect",
    "rest_effect",
    "teammates_effect",
    "recent_minutes",
    "season_minutes",
)


def upgrade() -> None:
    with op.batch_alter_table("stat_projections") as table:
        table.add_column(sa.Column("popular_bet_rank", sa.Integer(), nullable=True))
        for name in EFFECTS:
            table.add_column(sa.Column(name, sa.Double(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("stat_projections") as table:
        for name in reversed(EFFECTS):
            table.drop_column(name)
        table.drop_column("popular_bet_rank")
