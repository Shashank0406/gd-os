"""Snack and drink catalog, with sales that can attach to a session."""

from alembic import op
import sqlalchemy as sa

revision = "0021_pos"
down_revision = "0020_venue_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pos_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("category", sa.String(length=16), nullable=False),
        sa.Column("price_rupees", sa.Numeric(12, 2), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint("price_rupees >= 0", name="ck_pos_items_price_nonnegative"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_table(
        "pos_sales",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("item_code", sa.String(length=32), nullable=False),
        sa.Column("item_name", sa.String(length=80), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price_rupees", sa.Numeric(12, 2), nullable=False),
        sa.Column("amount_rupees", sa.Numeric(12, 2), nullable=False),
        sa.Column("payment_method", sa.String(length=16), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("customer_id", sa.Uuid(), nullable=True),
        sa.Column("staff_user_id", sa.Uuid(), nullable=False),
        sa.Column("sold_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_pos_sales_quantity_positive"),
        sa.CheckConstraint("amount_rupees >= 0", name="ck_pos_sales_amount_nonnegative"),
        sa.ForeignKeyConstraint(["item_id"], ["pos_items.id"]),
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"]),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["staff_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pos_sales_sold_at", "pos_sales", ["sold_at"])
    op.create_index("ix_pos_sales_session_id", "pos_sales", ["session_id"])


def downgrade() -> None:
    op.drop_index("ix_pos_sales_session_id", table_name="pos_sales")
    op.drop_index("ix_pos_sales_sold_at", table_name="pos_sales")
    op.drop_table("pos_sales")
    op.drop_table("pos_items")
