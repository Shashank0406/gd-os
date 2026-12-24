"""Store the café name, timezone, and cashier branding."""

from alembic import op
import sqlalchemy as sa

revision = "0020_venue_settings"
down_revision = "0019_play_recents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "venue_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cafe_name", sa.String(length=80), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("currency_code", sa.String(length=8), nullable=False),
        sa.Column("currency_symbol", sa.String(length=8), nullable=False),
        sa.Column("payment_methods", sa.String(length=64), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_venue_settings_one_cafe"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute(
        "INSERT INTO venue_settings (id, cafe_name, timezone, currency_code, currency_symbol, payment_methods) "
        "VALUES (1, 'Gamers District', 'Asia/Kolkata', 'INR', '₹', 'CASH,UPI,CARD')"
    )


def downgrade() -> None:
    op.drop_table("venue_settings")
