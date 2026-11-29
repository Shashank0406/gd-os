"""Lock a PC from the floor without pausing the bill."""

from alembic import op
import sqlalchemy as sa

revision = "0010_session_screen_lock"
down_revision = "0009_session_message"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sessions",
        sa.Column("screen_locked", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("sessions", "screen_locked")
