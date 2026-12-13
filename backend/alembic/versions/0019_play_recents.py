"""Remember the tiles each GD account launched."""

from alembic import op
import sqlalchemy as sa

revision = "0019_play_recents"
down_revision = "0018_launcher_phase"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "play_recents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("game_code", sa.String(length=32), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_id", "game_code", name="uq_play_recents_customer_game"),
    )


def downgrade() -> None:
    op.drop_table("play_recents")
