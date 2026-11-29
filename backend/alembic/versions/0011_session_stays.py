"""Record which station a session occupied, so a move splits use."""

from alembic import op
import sqlalchemy as sa

revision = "0011_session_stays"
down_revision = "0010_session_screen_lock"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "session_stays",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("sessions.id"), nullable=False),
        sa.Column("station_id", sa.Uuid(), sa.ForeignKey("stations.id"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("ended_at IS NULL OR ended_at >= started_at", name="ck_session_stays_end_after_start"),
    )
    op.create_index(
        "uq_session_stays_one_open",
        "session_stays",
        ["session_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
    )
    op.execute(
        """
        INSERT INTO session_stays (id, session_id, station_id, started_at, ended_at)
        SELECT gen_random_uuid(), id, station_id, started_at, ended_at
        FROM sessions
        """
    )


def downgrade() -> None:
    op.drop_index("uq_session_stays_one_open", table_name="session_stays")
    op.drop_table("session_stays")
