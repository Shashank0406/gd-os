"""Takings and station use for one café day. The day follows the café timezone, not UTC."""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.enums import PaymentMethod
from app.models.membership import CustomerMembership
from app.models.time_ledger import AccountTimeLot
from app.models.wallet import WalletEntry
from app.models.enums import WalletEntryKind
from app.models.play_session import Payment, PlaySession, SessionStay
from app.models.station import Station
from app.schemas.money import rupees, rupees_text
from app.services.cafe_clock import cafe_zone, timezone_name

METHODS = (PaymentMethod.CASH, PaymentMethod.UPI, PaymentMethod.CARD, PaymentMethod.FREE)


def kolkata_today(now: datetime | None = None, db: Session | None = None) -> date:
    zone = cafe_zone(db)
    moment = now or datetime.now(zone)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=ZoneInfo("UTC"))
    return moment.astimezone(zone).date()


def takings_for(db: Session, day: date) -> dict:
    zone_name = timezone_name(db)
    zone = cafe_zone(db)
    local_day = func.date(func.timezone(zone_name, Payment.recorded_at))
    rows = db.execute(
        select(Payment, Station.code)
        .join(PlaySession, PlaySession.id == Payment.session_id)
        .join(Station, Station.id == PlaySession.station_id)
        .where(local_day == day, Payment.method != PaymentMethod.WALLET)
        .order_by(Payment.recorded_at, Payment.id)
    ).all()
    totals = {method: Decimal("0.00") for method in METHODS}
    payments = []
    for payment, station_code in rows:
        amount = rupees(payment.amount_rupees)
        totals[payment.method] = rupees(totals[payment.method] + amount)
        recorded = payment.recorded_at
        if recorded.tzinfo is None:
            recorded = recorded.replace(tzinfo=ZoneInfo("UTC"))
        payments.append(
            {
                "recorded_at_local": recorded.astimezone(zone).isoformat(),
                "station_code": station_code,
                "method": payment.method.value,
                "amount_rupees": rupees_text(amount),
                "session_id": str(payment.session_id),
            }
        )
    sold_day = func.date(func.timezone(zone_name, CustomerMembership.sold_at))
    memberships = list(db.scalars(select(CustomerMembership).where(sold_day == day).order_by(CustomerMembership.sold_at)))
    for sold in memberships:
        amount = rupees(sold.price_rupees)
        totals[sold.payment_method] = rupees(totals[sold.payment_method] + amount)
        recorded = sold.sold_at
        if recorded.tzinfo is None:
            recorded = recorded.replace(tzinfo=ZoneInfo("UTC"))
        payments.append(
            {
                "recorded_at_local": recorded.astimezone(zone).isoformat(),
                "station_code": "MEMBER",
                "method": sold.payment_method.value,
                "amount_rupees": rupees_text(amount),
                "session_id": str(sold.id),
            }
        )
    wallet_day = func.date(func.timezone(zone_name, WalletEntry.recorded_at))
    topups = list(
        db.scalars(
            select(WalletEntry).where(wallet_day == day, WalletEntry.kind == WalletEntryKind.TOPUP).order_by(WalletEntry.recorded_at)
        )
    )
    for topup in topups:
        amount = rupees(topup.amount_rupees)
        totals[topup.payment_method] = rupees(totals[topup.payment_method] + amount)
        recorded = topup.recorded_at
        if recorded.tzinfo is None:
            recorded = recorded.replace(tzinfo=ZoneInfo("UTC"))
        payments.append(
            {
                "recorded_at_local": recorded.astimezone(zone).isoformat(),
                "station_code": "WALLET",
                "method": topup.payment_method.value,
                "amount_rupees": rupees_text(amount),
                "session_id": str(topup.id),
            }
        )
    time_day = func.date(func.timezone(zone_name, AccountTimeLot.sold_at))
    lots = list(db.scalars(select(AccountTimeLot).where(time_day == day).order_by(AccountTimeLot.sold_at)))
    for lot in lots:
        amount = rupees(lot.amount_rupees)
        totals[lot.payment_method] = rupees(totals[lot.payment_method] + amount)
        recorded = lot.sold_at
        if recorded.tzinfo is None:
            recorded = recorded.replace(tzinfo=ZoneInfo("UTC"))
        payments.append(
            {
                "recorded_at_local": recorded.astimezone(zone).isoformat(),
                "station_code": "TIME",
                "method": lot.payment_method.value,
                "amount_rupees": rupees_text(amount),
                "session_id": str(lot.id),
            }
        )
    payments.sort(key=lambda item: item["recorded_at_local"])
    total = rupees(sum(totals.values(), Decimal("0.00")))
    return {
        "date": day.isoformat(),
        "timezone": zone_name,
        "total_rupees": rupees_text(total),
        "by_method": [{"method": method.value, "amount_rupees": rupees_text(totals[method])} for method in METHODS],
        "payments": payments,
    }


def utilisation_for(db: Session, day: date, now: datetime | None = None) -> dict:
    moment = _utc(now)
    zone = cafe_zone(db)
    day_start = datetime.combine(day, time.min, tzinfo=zone)
    day_end = day_start + timedelta(days=1)
    stations = list(db.scalars(select(Station).where(Station.is_billable.is_(True)).order_by(Station.code)))
    station_ids = [station.id for station in stations]
    occupied = {station.id: 0 for station in stations}
    counted: dict = {station.id: set() for station in stations}
    stays = []
    if station_ids:
        stays = list(
            db.scalars(
                select(SessionStay).where(
                    SessionStay.station_id.in_(station_ids),
                    SessionStay.started_at < day_end,
                    or_(SessionStay.ended_at.is_(None), SessionStay.ended_at > day_start),
                )
            )
        )
    for stay in stays:
        begin = _utc(stay.started_at)
        stop = _utc(stay.ended_at) if stay.ended_at is not None else moment
        clip_start = max(begin, day_start)
        clip_end = min(stop, day_end, moment)
        if clip_end <= clip_start:
            continue
        occupied[stay.station_id] += int((clip_end - clip_start).total_seconds())
        counted[stay.station_id].add(stay.session_id)
    rows = [
        {
            "station_code": station.code,
            "occupied_seconds": occupied[station.id],
            "session_count": len(counted[station.id]),
        }
        for station in stations
    ]
    return {
        "date": day.isoformat(),
        "timezone": timezone_name(db),
        "occupied_seconds": sum(occupied.values()),
        "stations": rows,
    }


def _utc(moment: datetime | None) -> datetime:
    current = moment or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)
