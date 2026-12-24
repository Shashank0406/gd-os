"""Takings, station use, and the manager day report. The day follows the café timezone, not UTC."""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.enums import PaymentMethod
from app.models.identity import AuditLog, User
from app.models.membership import CustomerMembership
from app.models.time_ledger import AccountTimeLot, TimeProduct
from app.models.wallet import WalletEntry
from app.models.enums import WalletEntryKind
from app.models.play_session import Payment, PlaySession, SessionStay
from app.models.pos import PosSale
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
    pos_day = func.date(func.timezone(zone_name, PosSale.sold_at))
    snacks = list(
        db.scalars(
            select(PosSale).where(pos_day == day, PosSale.payment_method != PaymentMethod.WALLET).order_by(PosSale.sold_at)
        )
    )
    for snack in snacks:
        amount = rupees(snack.amount_rupees)
        totals[snack.payment_method] = rupees(totals[snack.payment_method] + amount)
        recorded = snack.sold_at
        if recorded.tzinfo is None:
            recorded = recorded.replace(tzinfo=ZoneInfo("UTC"))
        payments.append(
            {
                "recorded_at_local": recorded.astimezone(zone).isoformat(),
                "station_code": "POS",
                "method": snack.payment_method.value,
                "amount_rupees": rupees_text(amount),
                "session_id": str(snack.id),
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


def day_report_for(db: Session, day: date, now: datetime | None = None) -> dict:
    moment = _utc(now)
    takings = takings_for(db, day)
    utilisation = utilisation_for(db, day, now=moment)
    zone = cafe_zone(db)
    billable = len(utilisation["stations"])
    elapsed = _elapsed_seconds(day, zone, moment)
    available = billable * elapsed
    occupied = utilisation["occupied_seconds"]
    percent = Decimal("0.0") if available <= 0 else (Decimal(occupied) * Decimal(100) / Decimal(available))
    hours = {hour: {"amount": Decimal("0.00"), "count": 0} for hour in range(24)}
    for payment in takings["payments"]:
        recorded = datetime.fromisoformat(payment["recorded_at_local"])
        bucket = hours[recorded.hour]
        bucket["amount"] = rupees(bucket["amount"] + rupees(payment["amount_rupees"]))
        bucket["count"] += 1
    return {
        "date": day.isoformat(),
        "timezone": timezone_name(db),
        "takings": {
            "total_rupees": takings["total_rupees"],
            "by_method": takings["by_method"],
        },
        "occupancy": {
            "billable_stations": billable,
            "occupied_seconds": occupied,
            "available_seconds": available,
            "occupancy_percent": f"{percent.quantize(Decimal('0.1'))}",
            "stations": utilisation["stations"],
        },
        "revenue_by_hour": [
            {
                "hour": hour,
                "amount_rupees": rupees_text(hours[hour]["amount"]),
                "payment_count": hours[hour]["count"],
            }
            for hour in range(24)
        ],
        "revenue_by_package": _packages_for(db, day),
        "staff_actions": _staff_actions_for(db, day),
    }


def _elapsed_seconds(day: date, zone: ZoneInfo, moment: datetime) -> int:
    day_start = datetime.combine(day, time.min, tzinfo=zone)
    day_end = day_start + timedelta(days=1)
    local_now = moment.astimezone(zone)
    if local_now <= day_start:
        return 0
    stop = min(day_end, local_now)
    return int((stop - day_start).total_seconds())


def _packages_for(db: Session, day: date) -> list[dict]:
    zone_name = timezone_name(db)
    grouped: dict[tuple[str, str], dict] = {}

    def add(kind: str, code: str, name: str, amount: Decimal) -> None:
        key = (kind, code)
        row = grouped.get(key)
        if row is None:
            grouped[key] = {"kind": kind, "code": code, "name": name, "count": 1, "amount": rupees(amount)}
            return
        row["count"] += 1
        row["amount"] = rupees(row["amount"] + rupees(amount))

    names = {product.code: product.name for product in db.scalars(select(TimeProduct))}
    time_day = func.date(func.timezone(zone_name, AccountTimeLot.sold_at))
    for lot in db.scalars(select(AccountTimeLot).where(time_day == day)):
        add("TIME", lot.product_code, names.get(lot.product_code, lot.product_code), lot.amount_rupees)

    sold_day = func.date(func.timezone(zone_name, CustomerMembership.sold_at))
    membership_count = 0
    membership_amount = Decimal("0.00")
    for sold in db.scalars(select(CustomerMembership).where(sold_day == day)):
        membership_count += 1
        membership_amount = rupees(membership_amount + rupees(sold.price_rupees))
    if membership_count:
        grouped[("MEMBER", "MEMBER")] = {
            "kind": "MEMBER",
            "code": "MEMBER",
            "name": "Membership",
            "count": membership_count,
            "amount": membership_amount,
        }

    wallet_day = func.date(func.timezone(zone_name, WalletEntry.recorded_at))
    wallet_count = 0
    wallet_amount = Decimal("0.00")
    for topup in db.scalars(select(WalletEntry).where(wallet_day == day, WalletEntry.kind == WalletEntryKind.TOPUP)):
        wallet_count += 1
        wallet_amount = rupees(wallet_amount + rupees(topup.amount_rupees))
    if wallet_count:
        grouped[("WALLET", "WALLET")] = {
            "kind": "WALLET",
            "code": "WALLET",
            "name": "Wallet top-up",
            "count": wallet_count,
            "amount": wallet_amount,
        }

    local_day = func.date(func.timezone(zone_name, Payment.recorded_at))
    session_rows = db.execute(
        select(Payment, Station.device_type)
        .join(PlaySession, PlaySession.id == Payment.session_id)
        .join(Station, Station.id == PlaySession.station_id)
        .where(local_day == day, Payment.method != PaymentMethod.WALLET)
    ).all()
    for payment, device_type in session_rows:
        code = device_type.value if hasattr(device_type, "value") else str(device_type)
        add("SESSION", code, f"{code.replace('_', ' ').title()} session", payment.amount_rupees)

    pos_day = func.date(func.timezone(zone_name, PosSale.sold_at))
    for snack in db.scalars(select(PosSale).where(pos_day == day, PosSale.payment_method != PaymentMethod.WALLET)):
        add("POS", snack.item_code, snack.item_name, snack.amount_rupees)

    rows = list(grouped.values())
    rows.sort(key=lambda item: (-item["amount"], item["kind"], item["code"]))
    return [
        {
            "kind": row["kind"],
            "code": row["code"],
            "name": row["name"],
            "count": row["count"],
            "amount_rupees": rupees_text(row["amount"]),
        }
        for row in rows
    ]


def _staff_actions_for(db: Session, day: date) -> dict:
    zone_name = timezone_name(db)
    zone = cafe_zone(db)
    local_day = func.date(func.timezone(zone_name, AuditLog.created_at))
    rows = db.execute(
        select(AuditLog, User.username)
        .outerjoin(User, User.id == AuditLog.actor_user_id)
        .where(local_day == day)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    ).all()
    by_actor: dict[str, int] = {}
    by_action: dict[str, int] = {}
    recent = []
    for entry, username in rows:
        actor = username or "system"
        by_actor[actor] = by_actor.get(actor, 0) + 1
        by_action[entry.action] = by_action.get(entry.action, 0) + 1
        if len(recent) < 40:
            recorded = entry.created_at
            if recorded.tzinfo is None:
                recorded = recorded.replace(tzinfo=ZoneInfo("UTC"))
            recent.append(
                {
                    "created_at_local": recorded.astimezone(zone).isoformat(),
                    "actor_username": actor,
                    "action": entry.action,
                    "detail": entry.detail,
                }
            )
    return {
        "total": len(rows),
        "by_actor": [
            {"username": name, "count": count}
            for name, count in sorted(by_actor.items(), key=lambda item: (-item[1], item[0]))
        ],
        "by_action": [
            {"action": name, "count": count}
            for name, count in sorted(by_action.items(), key=lambda item: (-item[1], item[0]))
        ],
        "recent": recent,
    }


def _utc(moment: datetime | None) -> datetime:
    current = moment or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)
