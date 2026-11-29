import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, Enum, ForeignKey, Integer, Numeric, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import PaymentMethod


class MembershipPlan(Base):
    __tablename__ = "membership_plans"
    __table_args__ = (
        CheckConstraint("price_rupees >= 0", name="ck_membership_plans_price_nonnegative"),
        CheckConstraint("pc_hourly_rate_rupees >= 0", name="ck_membership_plans_pc_rate_nonnegative"),
        CheckConstraint("ps5_hourly_rate_rupees >= 0", name="ck_membership_plans_ps5_rate_nonnegative"),
        CheckConstraint("sim_hourly_rate_rupees >= 0", name="ck_membership_plans_sim_rate_nonnegative"),
        CheckConstraint("duration_days > 0", name="ck_membership_plans_duration_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    price_rupees: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    pc_hourly_rate_rupees: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    ps5_hourly_rate_rupees: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    sim_hourly_rate_rupees: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")


class CustomerMembership(Base):
    __tablename__ = "customer_memberships"
    __table_args__ = (
        CheckConstraint("price_rupees >= 0", name="ck_customer_memberships_price_nonnegative"),
        CheckConstraint("pc_hourly_rate_rupees >= 0", name="ck_customer_memberships_pc_rate_nonnegative"),
        CheckConstraint("ps5_hourly_rate_rupees >= 0", name="ck_customer_memberships_ps5_rate_nonnegative"),
        CheckConstraint("sim_hourly_rate_rupees >= 0", name="ck_customer_memberships_sim_rate_nonnegative"),
        CheckConstraint("ends_at > starts_at", name="ck_customer_memberships_end_after_start"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id"), nullable=False)
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("membership_plans.id"), nullable=False)
    plan_code: Mapped[str] = mapped_column(String(32), nullable=False)
    plan_name: Mapped[str] = mapped_column(String(80), nullable=False)
    price_rupees: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    pc_hourly_rate_rupees: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    ps5_hourly_rate_rupees: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    sim_hourly_rate_rupees: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_method: Mapped[PaymentMethod] = mapped_column(Enum(PaymentMethod, native_enum=False, length=16), nullable=False)
    staff_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sold_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
