from sqlalchemy import CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class VenueSettings(Base):
    """One café on this server. Self-hosted installs keep a single row."""

    __tablename__ = "venue_settings"
    __table_args__ = (CheckConstraint("id = 1", name="ck_venue_settings_one_cafe"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cafe_name: Mapped[str] = mapped_column(String(80), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(8), nullable=False)
    currency_symbol: Mapped[str] = mapped_column(String(8), nullable=False)
    payment_methods: Mapped[str] = mapped_column(String(64), nullable=False)
    lan_host: Mapped[str] = mapped_column(String(80), nullable=False, default="")
