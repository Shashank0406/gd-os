"""Take a station out of play, and put it back."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import DeviceType, StationStatus
from app.models.identity import User
from app.models.station import Station
from app.services.access import record_audit

SETTABLE = {StationStatus.AVAILABLE, StationStatus.MAINTENANCE, StationStatus.DISABLED}
OUT_OF_PLAY = {StationStatus.MAINTENANCE, StationStatus.DISABLED}


class StationError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def create_station(
    db: Session,
    *,
    code: str,
    display_name: str,
    device_type: DeviceType,
    staff: User,
) -> Station:
    station_code = code.strip().upper()
    name = display_name.strip()
    if not station_code or len(station_code) > 32:
        raise StationError(422, "Enter a station code")
    if not name or len(name) > 64:
        raise StationError(422, "Enter a station name")
    if db.scalar(select(Station.id).where(Station.code == station_code)) is not None:
        raise StationError(409, "That station code is already used")
    billable = device_type != DeviceType.ADMIN_WORKSTATION
    station = Station(
        code=station_code,
        display_name=name,
        device_type=device_type,
        status=StationStatus.AVAILABLE,
        is_customer_station=billable,
        is_billable=billable,
    )
    db.add(station)
    db.flush()
    record_audit(
        db,
        actor=staff,
        action="station.created",
        entity_type="station",
        entity_id=str(station.id),
        detail=f"code={station.code}; type={device_type.value}",
    )
    db.commit()
    db.refresh(station)
    return station


def set_station_status(
    db: Session,
    *,
    station_code: str,
    status: StationStatus,
    reason: str | None,
    staff: User,
) -> Station:
    if status not in SETTABLE:
        raise StationError(422, "Choose available, maintenance, or disabled")
    station = db.scalar(select(Station).where(Station.code == station_code))
    if station is None:
        raise StationError(404, "Station not found")
    if not station.is_customer_station or not station.is_billable:
        raise StationError(422, "This station stays on the floor")
    if station.status == StationStatus.IN_SESSION:
        raise StationError(409, "Close the session before changing this station")
    if station.status not in SETTABLE:
        raise StationError(409, "This station cannot change status right now")
    note = "" if reason is None else reason.strip()
    if status in OUT_OF_PLAY:
        if not note:
            raise StationError(422, "Enter a reason")
        if len(note) > 200:
            raise StationError(422, "Reason is too long")
        station.maintenance_reason = note
    else:
        station.maintenance_reason = None
    station.status = status
    record_audit(
        db,
        actor=staff,
        action="station.status_changed",
        entity_type="station",
        entity_id=str(station.id),
        detail=f"code={station.code}; status={status.value}; reason={note}",
    )
    db.commit()
    db.refresh(station)
    return station
