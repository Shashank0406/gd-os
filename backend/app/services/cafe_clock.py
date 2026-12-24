"""Café local time. Venue settings win over the process default."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session

from app.core.config import get_settings

_cached_timezone = None


class ClockError(Exception):
    def __init__(self, detail: str) -> None:
        self.detail = detail


def remember_timezone(name: str) -> None:
    global _cached_timezone
    _cached_timezone = name


def timezone_name(db: Session | None = None) -> str:
    if db is not None:
        from app.services.venue_settings import current_venue

        venue = current_venue(db)
        if venue is not None and venue.timezone:
            remember_timezone(venue.timezone)
            return venue.timezone
    if _cached_timezone:
        return _cached_timezone
    return get_settings().cafe_timezone or "Asia/Kolkata"


def cafe_zone(db: Session | None = None) -> ZoneInfo:
    name = timezone_name(db)
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ClockError("Unknown café timezone") from exc


def cafe_now(db: Session | None = None, moment: datetime | None = None) -> datetime:
    stamp = moment or datetime.now(timezone.utc)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(cafe_zone(db))
