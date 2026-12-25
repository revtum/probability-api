"""Mark each day's best bets. python -m app.sync.players fills them in."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("stat_projections", sa.Column("best_bet_rank", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("stat_projections", "best_bet_rank")
