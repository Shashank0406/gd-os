import uuid

from sqlalchemy import Boolean, CheckConstraint, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PlayApp(Base):
    """An app or game tile on the PC client after CCBoot."""

    __tablename__ = "play_apps"
    __table_args__ = (
        CheckConstraint("group_name IN ('apps', 'games')", name="ck_play_apps_group"),
        CheckConstraint("launch_kind IN ('protocol', 'executable')", name="ck_play_apps_launch_kind"),
        CheckConstraint("account_mode IN ('own', 'just_play')", name="ck_play_apps_account_mode"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    group_name: Mapped[str] = mapped_column(String(16), nullable=False)
    blurb: Mapped[str] = mapped_column(String(80), nullable=False)
    launch_uri: Mapped[str] = mapped_column(String(200), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    description: Mapped[str | None] = mapped_column(String(400))
    genre: Mapped[str | None] = mapped_column(String(40))
    publisher: Mapped[str | None] = mapped_column(String(80))
    cover_ref: Mapped[str | None] = mapped_column(String(200))
    executable_path: Mapped[str | None] = mapped_column(String(260))
    launch_arguments: Mapped[str | None] = mapped_column(String(200))
    working_directory: Mapped[str | None] = mapped_column(String(260))
    process_name: Mapped[str | None] = mapped_column(String(80))
    launch_kind: Mapped[str] = mapped_column(String(16), nullable=False, default="protocol", server_default="protocol")
    account_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="own", server_default="own")
    save_allowlist: Mapped[str | None] = mapped_column(String(500))
