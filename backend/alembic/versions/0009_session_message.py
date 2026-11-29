"""Cashier note shown on the paired PC play screen."""

from alembic import op
import sqlalchemy as sa

revision = "0009_session_message"
down_revision = "0008_session_pause"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sessions", sa.Column("player_message", sa.String(length=200), nullable=True))
    op.add_column("sessions", sa.Column("player_message_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("sessions", "player_message_at")
    op.drop_column("sessions", "player_message")
