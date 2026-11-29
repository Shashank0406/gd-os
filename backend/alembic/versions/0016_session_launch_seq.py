"""Count each play-home launch so the agent can start the same app twice."""

from alembic import op
import sqlalchemy as sa

revision = "0016_session_launch_seq"
down_revision = "0015_prepaid_account_time"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sessions",
        sa.Column("launch_seq", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("sessions", "launch_seq")
