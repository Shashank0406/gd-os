import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.db.session import get_db
from app.models.enums import PaymentMethod
from app.models.identity import User
from app.models.membership import CustomerMembership, MembershipPlan
from app.schemas.money import rupees_text
from app.services.memberships import MembershipError, list_plans, sell_membership, update_plan

router = APIRouter(tags=["memberships"])
KOLKATA = ZoneInfo("Asia/Kolkata")


class MembershipPlanOut(BaseModel):
    id: str
    code: str
    name: str
    duration_days: int
    price_rupees: str
    pc_hourly_rate_rupees: str
    ps5_hourly_rate_rupees: str
    sim_hourly_rate_rupees: str


class MembershipPlanPatch(BaseModel):
    price_rupees: str | None = None
    pc_hourly_rate_rupees: str | None = None
    ps5_hourly_rate_rupees: str | None = None
    sim_hourly_rate_rupees: str | None = None
    duration_days: int | None = None


class SellIn(BaseModel):
    plan_code: str
    payment_method: PaymentMethod


class CustomerMembershipOut(BaseModel):
    id: str
    customer_id: str
    plan_code: str
    plan_name: str
    price_rupees: str
    pc_hourly_rate_rupees: str
    ps5_hourly_rate_rupees: str
    sim_hourly_rate_rupees: str
    payment_method: PaymentMethod
    starts_at_utc: str
    ends_at_utc: str
    ends_at_local: str


def _plan_out(plan: MembershipPlan) -> MembershipPlanOut:
    return MembershipPlanOut(
        id=str(plan.id),
        code=plan.code,
        name=plan.name,
        duration_days=plan.duration_days,
        price_rupees=rupees_text(plan.price_rupees),
        pc_hourly_rate_rupees=rupees_text(plan.pc_hourly_rate_rupees),
        ps5_hourly_rate_rupees=rupees_text(plan.ps5_hourly_rate_rupees),
        sim_hourly_rate_rupees=rupees_text(plan.sim_hourly_rate_rupees),
    )


def _sold_out(sold: CustomerMembership) -> CustomerMembershipOut:
    ends = sold.ends_at
    if ends.tzinfo is None:
        ends = ends.replace(tzinfo=timezone.utc)
    return CustomerMembershipOut(
        id=str(sold.id),
        customer_id=str(sold.customer_id),
        plan_code=sold.plan_code,
        plan_name=sold.plan_name,
        price_rupees=rupees_text(sold.price_rupees),
        pc_hourly_rate_rupees=rupees_text(sold.pc_hourly_rate_rupees),
        ps5_hourly_rate_rupees=rupees_text(sold.ps5_hourly_rate_rupees),
        sim_hourly_rate_rupees=rupees_text(sold.sim_hourly_rate_rupees),
        payment_method=sold.payment_method,
        starts_at_utc=sold.starts_at.isoformat(),
        ends_at_utc=sold.ends_at.isoformat(),
        ends_at_local=ends.astimezone(KOLKATA).isoformat(),
    )


def _call(action):
    try:
        return action()
    except MembershipError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/memberships", response_model=list[MembershipPlanOut])
def memberships(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("pricing.read")),
) -> list[MembershipPlanOut]:
    return [_plan_out(plan) for plan in list_plans(db)]


@router.patch("/memberships/{plan_id}", response_model=MembershipPlanOut)
def patch_membership(
    plan_id: uuid.UUID,
    body: MembershipPlanPatch,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("pricing.write")),
) -> MembershipPlanOut:
    plan = _call(
        lambda: update_plan(
            db,
            plan_id=str(plan_id),
            staff=staff,
            price_rupees=body.price_rupees,
            pc_hourly_rate_rupees=body.pc_hourly_rate_rupees,
            ps5_hourly_rate_rupees=body.ps5_hourly_rate_rupees,
            sim_hourly_rate_rupees=body.sim_hourly_rate_rupees,
            duration_days=body.duration_days,
        )
    )
    return _plan_out(plan)


@router.post("/customers/{customer_id}/memberships", response_model=CustomerMembershipOut, status_code=201)
def sell(
    customer_id: uuid.UUID,
    body: SellIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("customers.write")),
) -> CustomerMembershipOut:
    sold = _call(
        lambda: sell_membership(
            db,
            customer_id=str(customer_id),
            staff=staff,
            plan_code=body.plan_code,
            payment_method=body.payment_method,
        )
    )
    return _sold_out(sold)
