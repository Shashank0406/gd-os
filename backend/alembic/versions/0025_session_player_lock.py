"""Let a player lock a PC for a break without signing out."""

from alembic import op
import sqlalchemy as sa

revision = "0025_session_player_lock"
down_revision = "0024_customer_email_google"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sessions",
        sa.Column("player_locked", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("sessions", "player_locked")
