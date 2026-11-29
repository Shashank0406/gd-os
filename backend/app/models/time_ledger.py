import uuid
from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, Enum, ForeignKey, Integer, Numeric, String, Time, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import PaymentMethod, TimeValidity


class TimeProduct(Base):
    __tablename__ = "time_products"
    __table_args__ = (
        CheckConstraint("price_rupees >= 0", name="ck_time_products_price_nonnegative"),
        CheckConstraint("duration_seconds > 0", name="ck_time_products_duration_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    price_rupees: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    happy_hour_price_rupees: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    happy_hour_days: Mapped[str | None] = mapped_column(String(32))
    happy_hour_start_local: Mapped[time | None] = mapped_column(Time)
    happy_hour_end_local: Mapped[time | None] = mapped_column(Time)
    validity: Mapped[TimeValidity] = mapped_column(Enum(TimeValidity, native_enum=False, length=16), nullable=False)
    validity_days: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")


class AccountTimeLot(Base):
    __tablename__ = "account_time_lots"
    __table_args__ = (
        CheckConstraint("seconds_remaining >= 0", name="ck_account_time_lots_remaining_nonnegative"),
        CheckConstraint("amount_rupees >= 0", name="ck_account_time_lots_amount_nonnegative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id"), nullable=False)
    product_code: Mapped[str] = mapped_column(String(32), nullable=False)
    seconds_remaining: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    amount_rupees: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_method: Mapped[PaymentMethod] = mapped_column(Enum(PaymentMethod, native_enum=False, length=16), nullable=False)
    staff_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    sold_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
