"""Catalog launch fields, venue accounts, cleanup rules, and cloud saves."""

from alembic import op
import sqlalchemy as sa

revision = "0018_launcher_phase"
down_revision = "0017_play_apps"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("play_apps", sa.Column("description", sa.String(length=400), nullable=True))
    op.add_column("play_apps", sa.Column("genre", sa.String(length=40), nullable=True))
    op.add_column("play_apps", sa.Column("publisher", sa.String(length=80), nullable=True))
    op.add_column("play_apps", sa.Column("cover_ref", sa.String(length=200), nullable=True))
    op.add_column("play_apps", sa.Column("executable_path", sa.String(length=260), nullable=True))
    op.add_column("play_apps", sa.Column("launch_arguments", sa.String(length=200), nullable=True))
    op.add_column("play_apps", sa.Column("working_directory", sa.String(length=260), nullable=True))
    op.add_column("play_apps", sa.Column("process_name", sa.String(length=80), nullable=True))
    op.add_column("play_apps", sa.Column("launch_kind", sa.String(length=16), nullable=False, server_default="protocol"))
    op.add_column("play_apps", sa.Column("account_mode", sa.String(length=16), nullable=False, server_default="own"))
    op.add_column("play_apps", sa.Column("save_allowlist", sa.String(length=500), nullable=True))
    op.create_check_constraint("ck_play_apps_launch_kind", "play_apps", "launch_kind IN ('protocol', 'executable')")
    op.create_check_constraint("ck_play_apps_account_mode", "play_apps", "account_mode IN ('own', 'just_play')")

    op.create_table(
        "venue_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("launcher", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=False),
        sa.Column("secret_ciphertext", sa.String(length=2000), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="available"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("launcher", "label", name="uq_venue_accounts_launcher_label"),
        sa.CheckConstraint("status IN ('available', 'disabled')", name="ck_venue_accounts_status"),
    )
    op.create_table(
        "venue_checkouts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("station_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("game_code", sa.String(length=32), nullable=False),
        sa.Column("checked_out_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("game_running", sa.Boolean(), nullable=False, server_default="false"),
        sa.ForeignKeyConstraint(["account_id"], ["venue_accounts.id"]),
        sa.ForeignKeyConstraint(["station_id"], ["stations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_venue_checkouts_open_account",
        "venue_checkouts",
        ["account_id"],
        unique=True,
        postgresql_where=sa.text("released_at IS NULL"),
    )
    op.create_table(
        "cleanup_rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("value", sa.String(length=260), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("kind IN ('process', 'directory')", name="ck_cleanup_rules_kind"),
    )
    op.create_table(
        "cloud_saves",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("game_code", sa.String(length=32), nullable=False),
        sa.Column("relative_path", sa.String(length=200), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_id", "game_code", "relative_path", name="uq_cloud_saves_customer_path"),
    )


def downgrade() -> None:
    op.drop_table("cloud_saves")
    op.drop_table("cleanup_rules")
    op.drop_index("uq_venue_checkouts_open_account", table_name="venue_checkouts")
    op.drop_table("venue_checkouts")
    op.drop_table("venue_accounts")
    op.drop_constraint("ck_play_apps_account_mode", "play_apps", type_="check")
    op.drop_constraint("ck_play_apps_launch_kind", "play_apps", type_="check")
    op.drop_column("play_apps", "save_allowlist")
    op.drop_column("play_apps", "account_mode")
    op.drop_column("play_apps", "launch_kind")
    op.drop_column("play_apps", "process_name")
    op.drop_column("play_apps", "working_directory")
    op.drop_column("play_apps", "launch_arguments")
    op.drop_column("play_apps", "executable_path")
    op.drop_column("play_apps", "cover_ref")
    op.drop_column("play_apps", "publisher")
    op.drop_column("play_apps", "genre")
    op.drop_column("play_apps", "description")
