"""Pause an open session. Billable time stops until resume."""

from alembic import op
import sqlalchemy as sa

revision = "0008_session_pause"
down_revision = "0007_reservations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sessions",
        sa.Column("pause_seconds", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("sessions", sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint("ck_sessions_pause_nonnegative", "sessions", "pause_seconds >= 0")


def downgrade() -> None:
    op.drop_constraint("ck_sessions_pause_nonnegative", "sessions", type_="check")
    op.drop_column("sessions", "paused_at")
    op.drop_column("sessions", "pause_seconds")
