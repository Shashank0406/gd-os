import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class VenueAccount(Base):
    """A café-owned launcher login. The secret is ciphertext and never sent to a PC."""

    __tablename__ = "venue_accounts"
    __table_args__ = (
        CheckConstraint("status IN ('available', 'disabled')", name="ck_venue_accounts_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    launcher: Mapped[str] = mapped_column(String(32), nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    secret_ciphertext: Mapped[str] = mapped_column(String(2000), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="available", server_default="available")


class VenueCheckout(Base):
    __tablename__ = "venue_checkouts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("venue_accounts.id"), nullable=False)
    station_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stations.id"), nullable=False)
    session_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    game_code: Mapped[str] = mapped_column(String(32), nullable=False)
    checked_out_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    game_running: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
