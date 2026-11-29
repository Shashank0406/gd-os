import uuid
from datetime import datetime, time, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.db.session import get_db
from app.models.identity import User
from app.models.pricing import Package, PriceChangeLog, PricingPlan, PricingSchedule
from app.schemas.catalog import CatalogOut, PackageOut, PricingPlanOut, ScheduleOut
from app.schemas.money import rupees, rupees_text
from app.services.access import record_audit
from app.services.pricing import (
    PricingError,
    clear_station_override,
    create_schedule,
    deactivate_schedule,
    hourly_rate_at,
    upsert_station_override,
)

router = APIRouter(tags=["pricing"])


class PlanPriceIn(BaseModel):
    hourly_rate_rupees: Decimal | None = None
    billing_increment_seconds: int | None = None
    minimum_duration_seconds: int | None = None

    @field_validator("hourly_rate_rupees")
    @classmethod
    def within_range(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        amount = rupees(value)
        if amount < 0 or amount > Decimal("1000000.00"):
            raise ValueError("Hourly rate must be from 0.00 to 1000000.00 rupees")
        return amount

    @field_validator("billing_increment_seconds")
    @classmethod
    def increment_range(cls, value: int | None) -> int | None:
        if value is None:
            return None
        if value < 1 or value > 3600:
            raise ValueError("Billing increment must be from 1 to 3600 seconds")
        return value

    @field_validator("minimum_duration_seconds")
    @classmethod
    def minimum_range(cls, value: int | None) -> int | None:
        if value is None:
            return None
        if value < 0 or value > 86400:
            raise ValueError("Minimum duration must be from 0 to 86400 seconds")
        return value


class PackagePriceIn(BaseModel):
    price_rupees: Decimal

    @field_validator("price_rupees")
    @classmethod
    def package_within_range(cls, value: Decimal) -> Decimal:
        amount = rupees(value)
        if amount < 0 or amount > Decimal("1000000.00"):
            raise ValueError("Package price must be from 0.00 to 1000000.00 rupees")
        return amount


class StationOverrideIn(BaseModel):
    hourly_rate_rupees: Decimal
    billing_increment_seconds: int | None = None
    minimum_duration_seconds: int | None = None

    @field_validator("hourly_rate_rupees")
    @classmethod
    def override_rate(cls, value: Decimal) -> Decimal:
        amount = rupees(value)
        if amount < 0 or amount > Decimal("1000000.00"):
            raise ValueError("Hourly rate must be from 0.00 to 1000000.00 rupees")
        return amount


class ScheduleIn(BaseModel):
    label: str
    days_of_week: list[int]
    start_local_time: time
    end_local_time: time
    hourly_rate_rupees: Decimal


def _call(action):
    try:
        return action()
    except PricingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


def _schedule_out(schedule: PricingSchedule) -> ScheduleOut:
    return ScheduleOut(
        id=schedule.id,
        pricing_plan_id=schedule.pricing_plan_id,
        label=schedule.label,
        days_of_week=schedule.days_of_week,
        start_local_time=schedule.start_local_time.strftime("%H:%M"),
        end_local_time=schedule.end_local_time.strftime("%H:%M"),
        hourly_rate_rupees=rupees_text(schedule.hourly_rate_rupees),
        is_active=schedule.is_active,
    )


@router.get("/pricing", response_model=CatalogOut)
def get_pricing(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("pricing.read")),
) -> CatalogOut:
    plans = list(db.scalars(select(PricingPlan).order_by(PricingPlan.device_type, PricingPlan.name)))
    packages = list(db.scalars(select(Package).order_by(Package.sort_order, Package.code)))
    schedules = list(
        db.scalars(
            select(PricingSchedule)
            .where(PricingSchedule.is_active.is_(True))
            .order_by(PricingSchedule.start_local_time, PricingSchedule.label)
        )
    )
    now = datetime.now(timezone.utc)
    from app.services.time_ledger import happy_hour_open

    priced: list[PricingPlanOut] = []
    for plan in plans:
        item = PricingPlanOut.model_validate(plan)
        try:
            rate, label = hourly_rate_at(db, plan, now)
        except PricingError:
            rate, label = rupees(plan.hourly_rate_rupees), None
        priced.append(item.model_copy(update={"effective_hourly_rate_rupees": rate, "effective_label": label}))
    return CatalogOut(
        plans=priced,
        packages=packages,
        schedules=[_schedule_out(schedule) for schedule in schedules],
        schedule_count=len(schedules),
        happy_hour_open=happy_hour_open(db, now),
    )


@router.patch("/pricing/plans/{plan_id}", response_model=PricingPlanOut)
def update_plan_price(
    plan_id: uuid.UUID,
    body: PlanPriceIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("pricing.write")),
) -> PricingPlan:
    plan = db.get(PricingPlan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Pricing plan not found")
    if (
        body.hourly_rate_rupees is None
        and body.billing_increment_seconds is None
        and body.minimum_duration_seconds is None
    ):
        raise HTTPException(status_code=422, detail="Choose a rate, increment, or minimum")
    changed = False
    if body.hourly_rate_rupees is not None and rupees(plan.hourly_rate_rupees) != body.hourly_rate_rupees:
        old = rupees(plan.hourly_rate_rupees)
        plan.hourly_rate_rupees = body.hourly_rate_rupees
        _log_plan_change(db, plan, actor, "hourly_rate_rupees", rupees_text(old), rupees_text(body.hourly_rate_rupees))
        changed = True
    if body.billing_increment_seconds is not None and plan.billing_increment_seconds != body.billing_increment_seconds:
        old = str(plan.billing_increment_seconds)
        plan.billing_increment_seconds = body.billing_increment_seconds
        _log_plan_change(db, plan, actor, "billing_increment_seconds", old, str(body.billing_increment_seconds))
        changed = True
    if body.minimum_duration_seconds is not None and plan.minimum_duration_seconds != body.minimum_duration_seconds:
        old = str(plan.minimum_duration_seconds)
        plan.minimum_duration_seconds = body.minimum_duration_seconds
        _log_plan_change(db, plan, actor, "minimum_duration_seconds", old, str(body.minimum_duration_seconds))
        changed = True
    if changed:
        db.commit()
        db.refresh(plan)
    return plan


@router.patch("/pricing/packages/{package_id}", response_model=PackageOut)
def update_package_price(
    package_id: uuid.UUID,
    body: PackagePriceIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("pricing.write")),
) -> Package:
    package = db.get(Package, package_id)
    if package is None:
        raise HTTPException(status_code=404, detail="Package not found")
    old = rupees(package.price_rupees)
    new = body.price_rupees
    if old != new:
        package.price_rupees = new
        db.add(
            PriceChangeLog(
                entity_type="package",
                entity_id=package.id,
                field_name="price_rupees",
                old_value=rupees_text(old),
                new_value=rupees_text(new),
                actor_label=actor.username,
                note="price updated",
            )
        )
        record_audit(
            db,
            actor=actor,
            action="pricing.package_updated",
            entity_type="package",
            entity_id=str(package.id),
            detail=f"{package.code}: {rupees_text(old)} -> {rupees_text(new)}",
        )
        db.commit()
        db.refresh(package)
    return package


@router.post("/pricing/stations/{station_id}/override", response_model=PricingPlanOut)
def set_station_override(
    station_id: uuid.UUID,
    body: StationOverrideIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("pricing.write")),
) -> PricingPlan:
    return _call(
        lambda: upsert_station_override(
            db,
            station_id=str(station_id),
            hourly_rate_rupees=body.hourly_rate_rupees,
            billing_increment_seconds=body.billing_increment_seconds,
            minimum_duration_seconds=body.minimum_duration_seconds,
            staff=staff,
        )
    )


@router.post("/pricing/stations/{station_id}/override/clear", status_code=204)
def remove_station_override(
    station_id: uuid.UUID,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("pricing.write")),
) -> Response:
    _call(lambda: clear_station_override(db, station_id=str(station_id), staff=staff))
    return Response(status_code=204)


@router.post("/pricing/plans/{plan_id}/schedules", response_model=ScheduleOut, status_code=201)
def add_schedule(
    plan_id: uuid.UUID,
    body: ScheduleIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("pricing.write")),
) -> ScheduleOut:
    schedule = _call(
        lambda: create_schedule(
            db,
            plan_id=str(plan_id),
            label=body.label,
            days_of_week=body.days_of_week,
            start_local_time=body.start_local_time,
            end_local_time=body.end_local_time,
            hourly_rate_rupees=body.hourly_rate_rupees,
            staff=staff,
        )
    )
    return _schedule_out(schedule)


@router.post("/pricing/schedules/{schedule_id}/deactivate", response_model=ScheduleOut)
def retire_schedule(
    schedule_id: uuid.UUID,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("pricing.write")),
) -> ScheduleOut:
    schedule = _call(lambda: deactivate_schedule(db, schedule_id=str(schedule_id), staff=staff))
    return _schedule_out(schedule)


def _log_plan_change(db: Session, plan: PricingPlan, actor: User, field_name: str, old_value: str, new_value: str) -> None:
    db.add(
        PriceChangeLog(
            entity_type="pricing_plan",
            entity_id=plan.id,
            field_name=field_name,
            old_value=old_value,
            new_value=new_value,
            actor_label=actor.username,
            note="price updated",
        )
    )
    record_audit(
        db,
        actor=actor,
        action="pricing.updated",
        entity_type="pricing_plan",
        entity_id=str(plan.id),
        detail=f"{plan.name}: {field_name} {old_value} -> {new_value}",
    )
