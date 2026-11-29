"""Customer wallet balance and ledger. Top-ups are takings. Spend is not."""

from alembic import op
import sqlalchemy as sa

revision = "0013_wallets"
down_revision = "0012_memberships"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "customers",
        sa.Column("wallet_balance_rupees", sa.Numeric(12, 2), server_default="0.00", nullable=False),
    )
    op.create_check_constraint("ck_customers_wallet_nonnegative", "customers", "wallet_balance_rupees >= 0")
    op.create_table(
        "wallet_entries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("customer_id", sa.Uuid(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("amount_rupees", sa.Numeric(12, 2), nullable=False),
        sa.Column("payment_method", sa.String(length=16), nullable=False),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("sessions.id")),
        sa.Column("staff_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("amount_rupees > 0", name="ck_wallet_entries_amount_positive"),
        sa.CheckConstraint("kind IN ('TOPUP', 'SPEND')", name="ck_wallet_entries_kind"),
    )
    op.create_index("ix_wallet_entries_customer_id", "wallet_entries", ["customer_id"])


def downgrade() -> None:
    op.drop_index("ix_wallet_entries_customer_id", table_name="wallet_entries")
    op.drop_table("wallet_entries")
    op.drop_constraint("ck_customers_wallet_nonnegative", "customers", type_="check")
    op.drop_column("customers", "wallet_balance_rupees")
