"""Sell a membership to a customer. New sessions can use the saved member rates."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.enums import DeviceType, PaymentMethod
from app.models.identity import User
from app.models.membership import CustomerMembership, MembershipPlan
from app.models.pricing import PriceChangeLog
from app.schemas.money import rupees, rupees_text
from app.services.access import record_audit


class MembershipError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def list_plans(db: Session) -> list[MembershipPlan]:
    return list(db.scalars(select(MembershipPlan).where(MembershipPlan.is_active.is_(True)).order_by(MembershipPlan.code)))


def active_membership(db: Session, customer_id, now: datetime | None = None) -> CustomerMembership | None:
    moment = _utc(now)
    return db.scalar(
        select(CustomerMembership)
        .where(
            CustomerMembership.customer_id == customer_id,
            CustomerMembership.starts_at <= moment,
            CustomerMembership.ends_at > moment,
        )
        .order_by(CustomerMembership.ends_at.desc())
    )


def coverage_end(db: Session, customer_id, now: datetime | None = None) -> CustomerMembership | None:
    moment = _utc(now)
    return db.scalar(
        select(CustomerMembership)
        .where(CustomerMembership.customer_id == customer_id, CustomerMembership.ends_at > moment)
        .order_by(CustomerMembership.ends_at.desc())
    )


def member_hourly_rate(membership: CustomerMembership, device_type: DeviceType):
    if device_type == DeviceType.PC:
        return membership.pc_hourly_rate_rupees
    if device_type == DeviceType.PS5:
        return membership.ps5_hourly_rate_rupees
    if device_type == DeviceType.RACING_SIMULATOR:
        return membership.sim_hourly_rate_rupees
    return None


def latest_membership(db: Session, customer_id) -> CustomerMembership | None:
    return db.scalar(
        select(CustomerMembership)
        .where(CustomerMembership.customer_id == customer_id)
        .order_by(CustomerMembership.ends_at.desc())
    )


def sell_membership(
    db: Session,
    *,
    customer_id: str,
    staff: User,
    plan_code: str,
    payment_method: PaymentMethod,
    now: datetime | None = None,
) -> CustomerMembership:
    moment = _utc(now)
    if payment_method not in {PaymentMethod.CASH, PaymentMethod.UPI, PaymentMethod.CARD}:
        raise MembershipError(422, "Choose cash, UPI, or card for the membership")
    customer = db.get(Customer, customer_id)
    if customer is None or not customer.is_active:
        raise MembershipError(404, "Customer not found")
    plan = db.scalar(select(MembershipPlan).where(MembershipPlan.code == plan_code, MembershipPlan.is_active.is_(True)))
    if plan is None:
        raise MembershipError(404, "Membership plan not found")
    latest = latest_membership(db, customer.id)
    starts_at = moment
    if latest is not None:
        latest_end = latest.ends_at
        if latest_end.tzinfo is None:
            latest_end = latest_end.replace(tzinfo=timezone.utc)
        if latest_end > moment:
            starts_at = latest_end
    sold = CustomerMembership(
        customer_id=customer.id,
        plan_id=plan.id,
        plan_code=plan.code,
        plan_name=plan.name,
        price_rupees=rupees(plan.price_rupees),
        pc_hourly_rate_rupees=rupees(plan.pc_hourly_rate_rupees),
        ps5_hourly_rate_rupees=rupees(plan.ps5_hourly_rate_rupees),
        sim_hourly_rate_rupees=rupees(plan.sim_hourly_rate_rupees),
        payment_method=payment_method,
        staff_user_id=staff.id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(days=plan.duration_days),
        sold_at=moment,
    )
    db.add(sold)
    record_audit(
        db,
        actor=staff,
        action="membership.sold",
        entity_type="customer",
        entity_id=str(customer.id),
        detail=f"plan={plan.code}; price={rupees_text(plan.price_rupees)}; method={payment_method.value}",
    )
    db.commit()
    db.refresh(sold)
    return sold


def update_plan(
    db: Session,
    *,
    plan_id: str,
    staff: User,
    price_rupees=None,
    pc_hourly_rate_rupees=None,
    ps5_hourly_rate_rupees=None,
    sim_hourly_rate_rupees=None,
    duration_days: int | None = None,
) -> MembershipPlan:
    plan = db.get(MembershipPlan, plan_id)
    if plan is None:
        raise MembershipError(404, "Membership plan not found")
    changed = []

    def _money(field_name: str, value, label: str) -> None:
        if value is None:
            return
        current = getattr(plan, field_name)
        if rupees(current) == rupees(value):
            return
        old = rupees_text(current)
        setattr(plan, field_name, rupees(value))
        changed.append(f"{label} {old} -> {rupees_text(getattr(plan, field_name))}")
        db.add(
            PriceChangeLog(
                entity_type="membership_plan",
                entity_id=plan.id,
                field_name=field_name,
                old_value=old,
                new_value=rupees_text(getattr(plan, field_name)),
                actor_label=staff.username,
                note="price updated",
            )
        )

    _money("price_rupees", price_rupees, "price")
    _money("pc_hourly_rate_rupees", pc_hourly_rate_rupees, "pc_hourly")
    _money("ps5_hourly_rate_rupees", ps5_hourly_rate_rupees, "ps5_hourly")
    _money("sim_hourly_rate_rupees", sim_hourly_rate_rupees, "sim_hourly")
    if duration_days is not None:
        if duration_days <= 0:
            raise MembershipError(422, "Membership days must be greater than zero")
        if plan.duration_days != duration_days:
            old_days = str(plan.duration_days)
            plan.duration_days = duration_days
            changed.append(f"days {old_days} -> {duration_days}")
            db.add(
                PriceChangeLog(
                    entity_type="membership_plan",
                    entity_id=plan.id,
                    field_name="duration_days",
                    old_value=old_days,
                    new_value=str(duration_days),
                    actor_label=staff.username,
                    note="price updated",
                )
            )
    if changed:
        record_audit(
            db,
            actor=staff,
            action="membership.plan_changed",
            entity_type="membership_plan",
            entity_id=str(plan.id),
            detail="; ".join(changed),
        )
        db.commit()
        db.refresh(plan)
    return plan


def _utc(moment: datetime | None) -> datetime:
    current = moment or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)
