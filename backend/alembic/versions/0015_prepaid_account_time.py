"""Prepaid GD account time and the Kokapet rate card."""

from alembic import op
import sqlalchemy as sa

revision = "0015_prepaid_account_time"
down_revision = "0014_member_device_rates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sessions", sa.Column("player_logged_in_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("sessions", sa.Column("clock_started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("sessions", sa.Column("launched_app", sa.String(32), nullable=True))
    op.alter_column("sessions", "staff_user_id", existing_type=sa.Uuid(), nullable=True)

    op.create_table(
        "time_products",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("price_rupees", sa.Numeric(12, 2), nullable=False),
        sa.Column("happy_hour_price_rupees", sa.Numeric(12, 2), nullable=True),
        sa.Column("happy_hour_days", sa.String(32), nullable=True),
        sa.Column("happy_hour_start_local", sa.Time(), nullable=True),
        sa.Column("happy_hour_end_local", sa.Time(), nullable=True),
        sa.Column("validity", sa.String(16), nullable=False),
        sa.Column("validity_days", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("code", name="uq_time_products_code"),
        sa.CheckConstraint("price_rupees >= 0", name="ck_time_products_price_nonnegative"),
        sa.CheckConstraint("duration_seconds > 0", name="ck_time_products_duration_positive"),
    )
    op.create_table(
        "account_time_lots",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("customer_id", sa.Uuid(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("product_code", sa.String(32), nullable=False),
        sa.Column("seconds_remaining", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("amount_rupees", sa.Numeric(12, 2), nullable=False),
        sa.Column("payment_method", sa.String(16), nullable=False),
        sa.Column("staff_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("sold_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("seconds_remaining >= 0", name="ck_account_time_lots_remaining_nonnegative"),
        sa.CheckConstraint("amount_rupees >= 0", name="ck_account_time_lots_amount_nonnegative"),
    )
    op.create_index("ix_account_time_lots_customer", "account_time_lots", ["customer_id"])

    op.execute("UPDATE pricing_plans SET hourly_rate_rupees = 200.00 WHERE device_type = 'PC' AND station_id IS NULL")
    op.execute("UPDATE pricing_plans SET hourly_rate_rupees = 200.00 WHERE device_type = 'PS5' AND station_id IS NULL")
    op.execute("UPDATE packages SET is_active = false WHERE code IN ('PS5-2H', 'PS5-3H')")
    op.execute("UPDATE packages SET price_rupees = 200.00, name = 'PS5 1 hour' WHERE code = 'PS5-1H'")
    op.execute("UPDATE packages SET price_rupees = 350.00 WHERE code = 'SIM-15'")
    op.execute("UPDATE packages SET price_rupees = 600.00 WHERE code = 'SIM-30'")
    op.execute("UPDATE packages SET price_rupees = 1000.00 WHERE code = 'SIM-60'")


def downgrade() -> None:
    op.drop_index("ix_account_time_lots_customer", table_name="account_time_lots")
    op.drop_table("account_time_lots")
    op.drop_table("time_products")
    op.drop_column("sessions", "launched_app")
    op.drop_column("sessions", "clock_started_at")
    op.drop_column("sessions", "player_logged_in_at")
    op.alter_column("sessions", "staff_user_id", existing_type=sa.Uuid(), nullable=False)
