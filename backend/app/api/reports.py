from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.db.session import get_db
from app.models.identity import User
from app.services.reports import day_report_for, kolkata_today, takings_for, utilisation_for

router = APIRouter(prefix="/reports", tags=["reports"])


class MethodTotal(BaseModel):
    method: str
    amount_rupees: str


class PaymentLine(BaseModel):
    recorded_at_local: str
    station_code: str
    method: str
    amount_rupees: str
    session_id: str


class TakingsOut(BaseModel):
    date: str
    timezone: str
    total_rupees: str
    by_method: list[MethodTotal]
    payments: list[PaymentLine]


@router.get("/takings", response_model=TakingsOut)
def takings(
    day: date | None = Query(default=None, alias="date"),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("sessions.read")),
) -> TakingsOut:
    return TakingsOut.model_validate(takings_for(db, day or kolkata_today(db=db)))


class StationUse(BaseModel):
    station_code: str
    occupied_seconds: int
    session_count: int


class UtilisationOut(BaseModel):
    date: str
    timezone: str
    occupied_seconds: int
    stations: list[StationUse]


@router.get("/utilisation", response_model=UtilisationOut)
def utilisation(
    day: date | None = Query(default=None, alias="date"),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("sessions.read")),
) -> UtilisationOut:
    return UtilisationOut.model_validate(
        utilisation_for(db, day or kolkata_today(db=db), now=datetime.now(timezone.utc))
    )


class TakingsSummary(BaseModel):
    total_rupees: str
    by_method: list[MethodTotal]


class OccupancyOut(BaseModel):
    billable_stations: int
    occupied_seconds: int
    available_seconds: int
    occupancy_percent: str
    stations: list[StationUse]


class HourRevenue(BaseModel):
    hour: int
    amount_rupees: str
    payment_count: int


class PackageRevenue(BaseModel):
    kind: str
    code: str
    name: str
    count: int
    amount_rupees: str


class StaffCount(BaseModel):
    username: str
    count: int


class ActionCount(BaseModel):
    action: str
    count: int


class StaffActionLine(BaseModel):
    created_at_local: str
    actor_username: str
    action: str
    detail: str | None


class StaffActionsOut(BaseModel):
    total: int
    by_actor: list[StaffCount]
    by_action: list[ActionCount]
    recent: list[StaffActionLine]


class DayReportOut(BaseModel):
    date: str
    timezone: str
    takings: TakingsSummary
    occupancy: OccupancyOut
    revenue_by_hour: list[HourRevenue]
    revenue_by_package: list[PackageRevenue]
    staff_actions: StaffActionsOut


@router.get("/day", response_model=DayReportOut)
def day_report(
    day: date | None = Query(default=None, alias="date"),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("audit.read")),
) -> DayReportOut:
    return DayReportOut.model_validate(
        day_report_for(db, day or kolkata_today(db=db), now=datetime.now(timezone.utc))
    )
