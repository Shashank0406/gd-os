"""Remember the café LAN address so booking QR codes are not localhost."""

from alembic import op
import sqlalchemy as sa

revision = "0023_venue_lan_host"
down_revision = "0022_customer_booking"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("venue_settings", sa.Column("lan_host", sa.String(length=80), nullable=False, server_default=""))


def downgrade() -> None:
    op.drop_column("venue_settings", "lan_host")
