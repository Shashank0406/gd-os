"""Prepaid PC time on a GD account. Money is taken at recharge, not at close."""

from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.enums import BillingMode, PaymentMethod, SessionStatus, TimeValidity
from app.models.identity import User
from app.models.play_session import PlaySession
from app.models.time_ledger import AccountTimeLot, TimeProduct
from app.schemas.money import rupees, rupees_text
from app.services.access import record_audit

KOLKATA = ZoneInfo("Asia/Kolkata")
CASH_IN = {PaymentMethod.CASH, PaymentMethod.UPI, PaymentMethod.CARD}


class TimeLedgerError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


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
    price = _price_at(product, moment)
    lot = AccountTimeLot(
        customer_id=customer.id,
        product_code=product.code,
        seconds_remaining=product.duration_seconds,
        expires_at=_expires_at(product, moment),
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
    _maybe_start_clocks(db, customer.id, moment)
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


def _price_at(product: TimeProduct, moment: datetime) -> Decimal:
    local = moment.astimezone(KOLKATA)
    if product.happy_hour_price_rupees is None or not product.happy_hour_days:
        return rupees(product.price_rupees)
    days = {int(part) for part in product.happy_hour_days.split(",") if part}
    if local.isoweekday() not in days:
        return rupees(product.price_rupees)
    start = product.happy_hour_start_local or time(11, 0)
    end = product.happy_hour_end_local or time(16, 0)
    clock = local.time()
    if start <= clock < end:
        return rupees(product.happy_hour_price_rupees)
    return rupees(product.price_rupees)


def _expires_at(product: TimeProduct, moment: datetime) -> datetime:
    local = moment.astimezone(KOLKATA)
    if product.validity == TimeValidity.SAME_DAY:
        next_midnight = datetime.combine(local.date() + timedelta(days=1), time(0, 0), tzinfo=KOLKATA)
        return next_midnight.astimezone(timezone.utc)
    days = product.validity_days or 30
    return moment + timedelta(days=days)


def _utc(moment: datetime | None) -> datetime:
    current = moment or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)
