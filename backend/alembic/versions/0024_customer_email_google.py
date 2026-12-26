"""Customer email, verification, and Google sign-in."""

from alembic import op
import sqlalchemy as sa

revision = "0024_customer_email_google"
down_revision = "0023_venue_lan_host"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("customers", sa.Column("email", sa.String(length=254), nullable=True))
    op.add_column("customers", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("customers", sa.Column("google_sub", sa.String(length=64), nullable=True))
    op.create_unique_constraint("uq_customers_email", "customers", ["email"])
    op.create_unique_constraint("uq_customers_google_sub", "customers", ["google_sub"])
    op.create_table(
        "customer_email_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("customer_id", sa.Uuid(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_customer_email_tokens_hash"),
    )


def downgrade() -> None:
    op.drop_table("customer_email_tokens")
    op.drop_constraint("uq_customers_google_sub", "customers", type_="unique")
    op.drop_constraint("uq_customers_email", "customers", type_="unique")
    op.drop_column("customers", "google_sub")
    op.drop_column("customers", "email_verified_at")
    op.drop_column("customers", "email")
