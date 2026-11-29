"""Café play-home apps and games live on the server."""

from alembic import op
import sqlalchemy as sa

revision = "0017_play_apps"
down_revision = "0016_session_launch_seq"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "play_apps",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("group_name", sa.String(length=16), nullable=False),
        sa.Column("blurb", sa.String(length=80), nullable=False),
        sa.Column("launch_uri", sa.String(length=200), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        sa.CheckConstraint("group_name IN ('apps', 'games')", name="ck_play_apps_group"),
    )


def downgrade() -> None:
    op.drop_table("play_apps")
