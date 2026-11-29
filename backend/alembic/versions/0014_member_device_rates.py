"""Member hourly rates for PS5 and racing simulators."""

from alembic import op
import sqlalchemy as sa

revision = "0014_member_device_rates"
down_revision = "0013_wallets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "membership_plans",
        sa.Column("ps5_hourly_rate_rupees", sa.Numeric(12, 2), server_default="200.00", nullable=False),
    )
    op.add_column(
        "membership_plans",
        sa.Column("sim_hourly_rate_rupees", sa.Numeric(12, 2), server_default="640.00", nullable=False),
    )
    op.create_check_constraint(
        "ck_membership_plans_ps5_rate_nonnegative",
        "membership_plans",
        "ps5_hourly_rate_rupees >= 0",
    )
    op.create_check_constraint(
        "ck_membership_plans_sim_rate_nonnegative",
        "membership_plans",
        "sim_hourly_rate_rupees >= 0",
    )
    op.add_column(
        "customer_memberships",
        sa.Column("ps5_hourly_rate_rupees", sa.Numeric(12, 2), server_default="200.00", nullable=False),
    )
    op.add_column(
        "customer_memberships",
        sa.Column("sim_hourly_rate_rupees", sa.Numeric(12, 2), server_default="640.00", nullable=False),
    )
    op.create_check_constraint(
        "ck_customer_memberships_ps5_rate_nonnegative",
        "customer_memberships",
        "ps5_hourly_rate_rupees >= 0",
    )
    op.create_check_constraint(
        "ck_customer_memberships_sim_rate_nonnegative",
        "customer_memberships",
        "sim_hourly_rate_rupees >= 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_customer_memberships_sim_rate_nonnegative", "customer_memberships", type_="check")
    op.drop_constraint("ck_customer_memberships_ps5_rate_nonnegative", "customer_memberships", type_="check")
    op.drop_column("customer_memberships", "sim_hourly_rate_rupees")
    op.drop_column("customer_memberships", "ps5_hourly_rate_rupees")
    op.drop_constraint("ck_membership_plans_sim_rate_nonnegative", "membership_plans", type_="check")
    op.drop_constraint("ck_membership_plans_ps5_rate_nonnegative", "membership_plans", type_="check")
    op.drop_column("membership_plans", "sim_hourly_rate_rupees")
    op.drop_column("membership_plans", "ps5_hourly_rate_rupees")
