"""Prepaid PC time on a GD account. Money is taken at recharge, not at close."""

from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.enums import BillingMode, PaymentMethod, SessionStatus, TimeValidity
from app.models.identity import User
from app.models.play_session import PlaySession
from app.models.time_ledger import AccountTimeLot, TimeProduct
from app.schemas.money import rupees, rupees_text
from app.services.access import record_audit
from app.services.cafe_clock import cafe_zone

CASH_IN = {PaymentMethod.CASH, PaymentMethod.UPI, PaymentMethod.CARD}


class TimeLedgerError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def update_product(
    db: Session,
    *,
    actor: User,
    product_id,
    price_rupees: Decimal | None = None,
    happy_hour_price_rupees: Decimal | None = None,
    happy_hour_days: str | None = None,
    happy_hour_start_local: str | None = None,
    happy_hour_end_local: str | None = None,
    fields: set[str] | None = None,
) -> TimeProduct:
    from app.models.pricing import PriceChangeLog

    product = db.get(TimeProduct, product_id)
    if product is None:
        raise TimeLedgerError(404, "Time product not found")
    changed = fields or set()
    notes: list[str] = []
    if "price_rupees" in changed and price_rupees is not None:
        old = rupees(product.price_rupees)
        new = rupees(price_rupees)
        if old != new:
            product.price_rupees = new
            db.add(
                PriceChangeLog(
                    entity_type="time_product",
                    entity_id=product.id,
                    field_name="price_rupees",
                    old_value=rupees_text(old),
                    new_value=rupees_text(new),
                    actor_label=actor.username,
                    note="price updated",
                )
            )
            notes.append(f"price {rupees_text(old)} -> {rupees_text(new)}")
    if "happy_hour_price_rupees" in changed and happy_hour_price_rupees is None:
        product.happy_hour_price_rupees = None
        product.happy_hour_days = None
        product.happy_hour_start_local = None
        product.happy_hour_end_local = None
        notes.append("happy hour cleared")
    elif any(
        key in changed
        for key in ("happy_hour_price_rupees", "happy_hour_days", "happy_hour_start_local", "happy_hour_end_local")
    ):
        if "happy_hour_price_rupees" in changed and happy_hour_price_rupees is not None:
            product.happy_hour_price_rupees = rupees(happy_hour_price_rupees)
            notes.append(f"happy hour {rupees_text(product.happy_hour_price_rupees)}")
        if "happy_hour_days" in changed:
            product.happy_hour_days = _days(happy_hour_days)
        if "happy_hour_start_local" in changed:
            product.happy_hour_start_local = _clock(happy_hour_start_local, "Start")
        if "happy_hour_end_local" in changed:
            product.happy_hour_end_local = _clock(happy_hour_end_local, "End")
        if product.happy_hour_price_rupees is not None:
            if not product.happy_hour_days:
                product.happy_hour_days = "1,2,3,4"
            if product.happy_hour_start_local is None:
                product.happy_hour_start_local = time(11, 0)
            if product.happy_hour_end_local is None:
                product.happy_hour_end_local = time(16, 0)
            if product.happy_hour_start_local >= product.happy_hour_end_local:
                raise TimeLedgerError(422, "Happy hour must end after it starts")
    if notes:
        record_audit(
            db,
            actor=actor,
            action="pricing.time_product_updated",
            entity_type="time_product",
            entity_id=str(product.id),
            detail=f"{product.code}: {'; '.join(notes)}",
        )
        db.commit()
        db.refresh(product)
    return product


def list_products(db: Session) -> list[TimeProduct]:
    return list(db.scalars(select(TimeProduct).where(TimeProduct.is_active.is_(True)).order_by(TimeProduct.sort_order, TimeProduct.code)))


def remaining_seconds(db: Session, customer_id, now: datetime | None = None) -> int:
    moment = _utc(now)
    total = 0
    for lot in _open_lots(db, customer_id, moment):
        total += lot.seconds_remaining
    return total


def session_remaining_seconds(db: Session, play: PlaySession, now: datetime | None = None) -> int:
    moment = _utc(now)
    from app.services.sessions import played_seconds

    if play.billing_mode == BillingMode.ACCOUNT_TIME and play.customer_id is not None:
        bank = remaining_seconds(db, play.customer_id, moment)
        if play.clock_started_at is None:
            return bank
        return max(0, bank - played_seconds(play, moment))
    purchased = play.purchased_seconds or 0
    if purchased <= 0:
        return 0
    return max(0, purchased - played_seconds(play, moment))


def recharge(
    db: Session,
    *,
    customer_id: str,
    staff: User,
    product_code: str,
    payment_method: PaymentMethod,
    now: datetime | None = None,
) -> AccountTimeLot:
    moment = _utc(now)
    if payment_method not in CASH_IN:
        raise TimeLedgerError(422, "Choose cash, UPI, or card for the recharge")
    customer = db.get(Customer, customer_id)
    if customer is None or not customer.is_active:
        raise TimeLedgerError(404, "Customer not found")
    product = db.scalar(select(TimeProduct).where(TimeProduct.code == product_code, TimeProduct.is_active.is_(True)))
    if product is None:
        raise TimeLedgerError(404, "Time product not found")
    price = _price_at(product, moment, db)
    lot = AccountTimeLot(
        customer_id=customer.id,
        product_code=product.code,
        seconds_remaining=product.duration_seconds,
        expires_at=_expires_at(product, moment, db),
        amount_rupees=price,
        payment_method=payment_method,
        staff_user_id=staff.id,
        sold_at=moment,
    )
    db.add(lot)
    record_audit(
        db,
        actor=staff,
        action="time.recharged",
        entity_type="customer",
        entity_id=str(customer.id),
        detail=f"product={product.code}; amount={rupees_text(price)}; method={payment_method.value}",
    )
    db.flush()
    start_ready_clocks(db, customer.id, moment)
    db.commit()
    db.refresh(lot)
    return lot


def deduct_played(db: Session, customer_id, seconds: int, now: datetime | None = None) -> None:
    if seconds <= 0:
        return
    moment = _utc(now)
    leftover = seconds
    for lot in _open_lots(db, customer_id, moment):
        if leftover <= 0:
            break
        take = min(lot.seconds_remaining, leftover)
        lot.seconds_remaining -= take
        leftover -= take


def start_ready_clocks(db: Session, customer_id, now: datetime | None = None) -> None:
    _maybe_start_clocks(db, customer_id, _utc(now))


def _maybe_start_clocks(db: Session, customer_id, moment: datetime) -> None:
    if remaining_seconds(db, customer_id, moment) <= 0:
        return
    plays = list(
        db.scalars(
            select(PlaySession).where(
                PlaySession.customer_id == customer_id,
                PlaySession.status == SessionStatus.ACTIVE,
            )
        )
    )
    for play in plays:
        if play.player_logged_in_at is None:
            continue
        bank = remaining_seconds(db, customer_id, moment)
        if play.clock_started_at is None:
            play.clock_started_at = moment
        play.purchased_seconds = bank
        play.scheduled_end_at = moment + timedelta(seconds=bank)


def _open_lots(db: Session, customer_id, moment: datetime) -> list[AccountTimeLot]:
    return list(
        db.scalars(
            select(AccountTimeLot)
            .where(
                AccountTimeLot.customer_id == customer_id,
                AccountTimeLot.seconds_remaining > 0,
                AccountTimeLot.expires_at > moment,
            )
            .order_by(AccountTimeLot.expires_at, AccountTimeLot.sold_at)
        )
    )


def happy_hour_open(db: Session, now: datetime | None = None) -> bool:
    moment = _utc(now)
    product = db.scalar(select(TimeProduct).where(TimeProduct.code == "PC-1H", TimeProduct.is_active.is_(True)))
    if product is None:
        return False
    return _in_happy_hour(product, moment, db)


def current_price(product: TimeProduct, now: datetime | None = None, db: Session | None = None) -> tuple[Decimal, bool]:
    moment = _utc(now)
    open_now = _in_happy_hour(product, moment, db)
    return _price_at(product, moment, db), open_now


def _price_at(product: TimeProduct, moment: datetime, db: Session | None = None) -> Decimal:
    if _in_happy_hour(product, moment, db):
        return rupees(product.happy_hour_price_rupees)
    return rupees(product.price_rupees)


def _in_happy_hour(product: TimeProduct, moment: datetime, db: Session | None = None) -> bool:
    if product.happy_hour_price_rupees is None or not product.happy_hour_days:
        return False
    local = moment.astimezone(cafe_zone(db))
    days = {int(part) for part in product.happy_hour_days.split(",") if part}
    if local.isoweekday() not in days:
        return False
    start = product.happy_hour_start_local or time(11, 0)
    end = product.happy_hour_end_local or time(16, 0)
    clock = local.time()
    return start <= clock < end


def _expires_at(product: TimeProduct, moment: datetime, db: Session | None = None) -> datetime:
    zone = cafe_zone(db)
    local = moment.astimezone(zone)
    if product.validity == TimeValidity.SAME_DAY:
        next_midnight = datetime.combine(local.date() + timedelta(days=1), time(0, 0), tzinfo=zone)
        return next_midnight.astimezone(timezone.utc)
    days = product.validity_days or 30
    return moment + timedelta(days=days)


def _days(value: str | None) -> str:
    if not value or not value.strip():
        raise TimeLedgerError(422, "Choose at least one happy-hour day")
    parts = []
    for part in value.split(","):
        day = part.strip()
        if not day:
            continue
        if not day.isdigit() or int(day) < 1 or int(day) > 7:
            raise TimeLedgerError(422, "Happy-hour days must be 1 (Monday) through 7 (Sunday)")
        if day not in parts:
            parts.append(day)
    if not parts:
        raise TimeLedgerError(422, "Choose at least one happy-hour day")
    return ",".join(sorted(parts, key=int))


def _clock(value: str | None, label: str) -> time:
    if not value or not value.strip():
        raise TimeLedgerError(422, f"{label} time is required")
    text = value.strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue
    raise TimeLedgerError(422, f"{label} time must be HH:MM")


def _utc(moment: datetime | None) -> datetime:
    current = moment or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)
