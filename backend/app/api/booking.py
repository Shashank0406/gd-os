import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_customer
from app.api.reservations import ReservationOut, _out
from app.db.session import get_db
from app.models.customer import Customer
from app.models.station import Station
from app.services.reservations import (
    ReservationError,
    book_reservation,
    cancel_reservation,
    upcoming_for_customer,
)
from app.core.config import get_settings
from app.services.lan import book_url, hostname_of, is_lan_ipv4
from app.services.venue_settings import ensure_venue, venue_out

router = APIRouter(prefix="/booking", tags=["booking"])


class BookIn(BaseModel):
    station_code: str
    starts_at: datetime
    duration_seconds: int


class StationChoice(BaseModel):
    code: str
    display_name: str
    device_type: str
    status: str


class BookingLinkOut(BaseModel):
    cafe_name: str
    url: str


def _call(action):
    try:
        return action()
    except ReservationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


def _request_host(request: Request) -> tuple[str, str]:
    forwarded = request.headers.get("x-forwarded-host")
    if forwarded:
        proto = request.headers.get("x-forwarded-proto") or request.url.scheme
        return proto, forwarded.split(",")[0].strip()
    host = request.headers.get("host") or request.url.netloc
    return request.url.scheme, host


def _saved_lan_host(db: Session) -> str:
    venue = ensure_venue(db)
    if venue.lan_host:
        return venue.lan_host
    return get_settings().cafe_lan_host.strip()


def _remember_lan_host(db: Session, request_host: str) -> None:
    host = hostname_of(request_host)
    if not is_lan_ipv4(host):
        return
    venue = ensure_venue(db)
    if venue.lan_host:
        return
    venue.lan_host = host
    db.commit()


def _book_url(request: Request, db: Session) -> str:
    scheme, host = _request_host(request)
    _remember_lan_host(db, host)
    return book_url(scheme=scheme, request_host=host, lan_host=_saved_lan_host(db))


@router.get("/link", response_model=BookingLinkOut)
def booking_link(request: Request, db: Session = Depends(get_db)) -> BookingLinkOut:
    venue = venue_out(ensure_venue(db))
    return BookingLinkOut(cafe_name=venue["cafe_name"], url=_book_url(request, db))


@router.get("/qr.svg")
def booking_qr(request: Request, db: Session = Depends(get_db)) -> Response:
    from io import BytesIO

    import segno

    qr = segno.make(_book_url(request, db), error="m")
    buffer = BytesIO()
    qr.save(buffer, kind="svg", scale=6, border=2, xmldecl=False, dark="#8ad4ee", light="#05070b")
    return Response(buffer.getvalue(), media_type="image/svg+xml")


@router.get("/stations", response_model=list[StationChoice])
def booking_stations(
    db: Session = Depends(get_db),
    _: Customer = Depends(get_current_customer),
) -> list[StationChoice]:
    rows = db.scalars(
        select(Station)
        .where(Station.is_billable.is_(True), Station.is_customer_station.is_(True))
        .order_by(Station.code)
    )
    return [
        StationChoice(
            code=station.code,
            display_name=station.display_name,
            device_type=station.device_type.value,
            status=station.status.value,
        )
        for station in rows
        if station.status.value not in {"MAINTENANCE", "DISABLED", "OFFLINE"}
    ]


@router.get("/mine", response_model=list[ReservationOut])
def my_bookings(
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> list[ReservationOut]:
    return [_out(db, reservation) for reservation in upcoming_for_customer(db, customer.id)]


@router.post("", response_model=ReservationOut, status_code=201)
def book(
    body: BookIn,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> ReservationOut:
    reservation = _call(
        lambda: book_reservation(
            db,
            station_code=body.station_code,
            staff=None,
            starts_at=body.starts_at,
            duration_seconds=body.duration_seconds,
            customer_id=str(customer.id),
        )
    )
    return _out(db, reservation)


@router.post("/{reservation_id}/cancel", response_model=ReservationOut)
def cancel(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> ReservationOut:
    reservation = _call(
        lambda: cancel_reservation(
            db,
            reservation_id=str(reservation_id),
            staff=None,
            customer_id=str(customer.id),
        )
    )
    return _out(db, reservation)
