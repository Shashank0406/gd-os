"""Membership plans and sold memberships on a customer."""

from alembic import op
import sqlalchemy as sa

revision = "0012_memberships"
down_revision = "0011_session_stays"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "membership_plans",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("price_rupees", sa.Numeric(12, 2), nullable=False),
        sa.Column("pc_hourly_rate_rupees", sa.Numeric(12, 2), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.UniqueConstraint("code", name="uq_membership_plans_code"),
        sa.CheckConstraint("price_rupees >= 0", name="ck_membership_plans_price_nonnegative"),
        sa.CheckConstraint("pc_hourly_rate_rupees >= 0", name="ck_membership_plans_pc_rate_nonnegative"),
        sa.CheckConstraint("duration_days > 0", name="ck_membership_plans_duration_positive"),
    )
    op.create_table(
        "customer_memberships",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("customer_id", sa.Uuid(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("plan_id", sa.Uuid(), sa.ForeignKey("membership_plans.id"), nullable=False),
        sa.Column("plan_code", sa.String(length=32), nullable=False),
        sa.Column("plan_name", sa.String(length=80), nullable=False),
        sa.Column("price_rupees", sa.Numeric(12, 2), nullable=False),
        sa.Column("pc_hourly_rate_rupees", sa.Numeric(12, 2), nullable=False),
        sa.Column("payment_method", sa.String(length=16), nullable=False),
        sa.Column("staff_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sold_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("price_rupees >= 0", name="ck_customer_memberships_price_nonnegative"),
        sa.CheckConstraint("pc_hourly_rate_rupees >= 0", name="ck_customer_memberships_pc_rate_nonnegative"),
        sa.CheckConstraint("ends_at > starts_at", name="ck_customer_memberships_end_after_start"),
    )
    op.create_index("ix_customer_memberships_customer_id", "customer_memberships", ["customer_id"])


def downgrade() -> None:
    op.drop_index("ix_customer_memberships_customer_id", table_name="customer_memberships")
    op.drop_table("customer_memberships")
    op.drop_table("membership_plans")
