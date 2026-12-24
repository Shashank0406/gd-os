"""Allow a GD account to book a station without a staff actor."""

from alembic import op
import sqlalchemy as sa

revision = "0022_customer_booking"
down_revision = "0021_pos"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("reservations", "staff_user_id", existing_type=sa.Uuid(), nullable=True)


def downgrade() -> None:
    op.alter_column("reservations", "staff_user_id", existing_type=sa.Uuid(), nullable=False)
