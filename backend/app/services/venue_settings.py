"""Read and update the one café on this server."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.identity import User
from app.models.venue_settings import VenueSettings
from app.services.access import record_audit
from app.services.cafe_clock import remember_timezone

ALLOWED_METHODS = ("CASH", "UPI", "CARD")


class VenueError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def current_venue(db: Session) -> VenueSettings | None:
    return db.get(VenueSettings, 1)


def ensure_venue(db: Session) -> VenueSettings:
    venue = current_venue(db)
    if venue is not None:
        remember_timezone(venue.timezone)
        return venue
    settings = get_settings()
    venue = VenueSettings(
        id=1,
        cafe_name="Gamers District",
        timezone=settings.cafe_timezone or "Asia/Kolkata",
        currency_code="INR",
        currency_symbol="₹",
        payment_methods="CASH,UPI,CARD",
        lan_host="",
    )
    db.add(venue)
    db.commit()
    db.refresh(venue)
    remember_timezone(venue.timezone)
    return venue


def venue_out(venue: VenueSettings) -> dict:
    methods = [part for part in venue.payment_methods.split(",") if part]
    return {
        "cafe_name": venue.cafe_name,
        "timezone": venue.timezone,
        "currency_code": venue.currency_code,
        "currency_symbol": venue.currency_symbol,
        "payment_methods": methods,
        "lan_host": venue.lan_host or "",
    }


def update_venue(
    db: Session,
    *,
    actor: User,
    cafe_name: str | None = None,
    timezone: str | None = None,
    currency_code: str | None = None,
    currency_symbol: str | None = None,
    payment_methods: list[str] | None = None,
    lan_host: str | None = None,
    fields: set[str] | None = None,
) -> VenueSettings:
    venue = ensure_venue(db)
    changed = fields or set()
    notes: list[str] = []
    if "cafe_name" in changed:
        name = (cafe_name or "").strip()
        if not name or len(name) > 80:
            raise VenueError(422, "Enter a café name")
        venue.cafe_name = name
        notes.append(f"name {name}")
    if "timezone" in changed:
        zone = (timezone or "").strip()
        try:
            ZoneInfo(zone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise VenueError(422, "Unknown café timezone") from exc
        venue.timezone = zone
        remember_timezone(zone)
        notes.append(f"timezone {zone}")
    if "currency_code" in changed:
        code = (currency_code or "").strip().upper()
        if not code or len(code) > 8:
            raise VenueError(422, "Enter a currency code")
        venue.currency_code = code
        notes.append(f"currency {code}")
    if "currency_symbol" in changed:
        symbol = (currency_symbol or "").strip()
        if not symbol or len(symbol) > 8:
            raise VenueError(422, "Enter a currency symbol")
        venue.currency_symbol = symbol
        notes.append(f"symbol {symbol}")
    if "payment_methods" in changed:
        methods = []
        for item in payment_methods or []:
            method = str(item).strip().upper()
            if method not in ALLOWED_METHODS:
                raise VenueError(422, "Choose cash, UPI, or card")
            if method not in methods:
                methods.append(method)
        if not methods:
            raise VenueError(422, "Choose at least one payment method")
        venue.payment_methods = ",".join(methods)
        notes.append("payments " + venue.payment_methods)
    if "lan_host" in changed:
        from app.services.lan import normalize_lan_host

        try:
            host = normalize_lan_host(lan_host or "")
        except ValueError as exc:
            raise VenueError(422, str(exc)) from exc
        venue.lan_host = host
        notes.append(f"lan {host or 'cleared'}")
    if notes:
        record_audit(
            db,
            actor=actor,
            action="venue.updated",
            entity_type="venue",
            entity_id="1",
            detail="; ".join(notes),
        )
        db.commit()
        db.refresh(venue)
    return venue
