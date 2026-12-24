"""Café snacks and drinks. A sale can attach to an open session without changing the play bill."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.enums import PaymentMethod, PosCategory, SessionStatus
from app.models.identity import User
from app.models.play_session import PlaySession
from app.models.pos import PosItem, PosSale
from app.schemas.money import rupees, rupees_text
from app.services.access import record_audit
from app.services.wallet import WalletError, spend

CASH_IN = {PaymentMethod.CASH, PaymentMethod.UPI, PaymentMethod.CARD, PaymentMethod.WALLET}


class PosError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def list_items(db: Session, *, include_hidden: bool = False) -> list[PosItem]:
    query = select(PosItem).order_by(PosItem.sort_order, PosItem.code)
    if not include_hidden:
        query = query.where(PosItem.is_active.is_(True))
    return list(db.scalars(query))


def create_item(
    db: Session,
    *,
    actor: User,
    code: str,
    name: str,
    category: PosCategory,
    price_rupees,
    sort_order: int = 0,
) -> PosItem:
    normalized = _code(code)
    if db.scalar(select(PosItem.id).where(PosItem.code == normalized)) is not None:
        raise PosError(409, "That snack code already exists")
    item = PosItem(
        code=normalized,
        name=name.strip() or normalized,
        category=category,
        price_rupees=rupees(price_rupees),
        is_active=True,
        sort_order=sort_order,
    )
    db.add(item)
    db.flush()
    record_audit(
        db,
        actor=actor,
        action="pos.item_created",
        entity_type="pos_item",
        entity_id=str(item.id),
        detail=f"code={item.code}; price={rupees_text(item.price_rupees)}",
    )
    db.commit()
    db.refresh(item)
    return item


def update_item(
    db: Session,
    *,
    actor: User,
    item_id,
    name: str | None = None,
    price_rupees=None,
    is_active: bool | None = None,
    category: PosCategory | None = None,
) -> PosItem:
    item = db.get(PosItem, item_id)
    if item is None:
        raise PosError(404, "Snack not found")
    if name is not None:
        item.name = name.strip() or item.name
    if price_rupees is not None:
        item.price_rupees = rupees(price_rupees)
    if is_active is not None:
        item.is_active = is_active
    if category is not None:
        item.category = category
    record_audit(
        db,
        actor=actor,
        action="pos.item_updated",
        entity_type="pos_item",
        entity_id=str(item.id),
        detail=f"code={item.code}; price={rupees_text(item.price_rupees)}; active={item.is_active}",
    )
    db.commit()
    db.refresh(item)
    return item


def sell_item(
    db: Session,
    *,
    staff: User,
    item_code: str,
    quantity: int,
    payment_method: PaymentMethod,
    session_id: str | None = None,
    customer_id: str | None = None,
    now: datetime | None = None,
) -> PosSale:
    moment = _utc(now)
    if quantity < 1 or quantity > 20:
        raise PosError(422, "Quantity must be from 1 to 20")
    if payment_method not in CASH_IN:
        raise PosError(422, "Choose cash, UPI, card, or wallet")
    item = db.scalar(select(PosItem).where(PosItem.code == item_code.strip().upper(), PosItem.is_active.is_(True)))
    if item is None:
        raise PosError(404, "Snack not found")
    play = None
    if session_id:
        play = db.get(PlaySession, session_id)
        if play is None or play.status != SessionStatus.ACTIVE:
            raise PosError(409, "That session is not open")
        if customer_id is None and play.customer_id is not None:
            customer_id = str(play.customer_id)
    customer = None
    if customer_id:
        customer = db.get(Customer, customer_id)
        if customer is None or not customer.is_active:
            raise PosError(404, "Customer not found")
    amount = rupees(rupees(item.price_rupees) * Decimal(quantity))
    if payment_method == PaymentMethod.WALLET:
        if customer is None:
            raise PosError(422, "Wallet needs a GD account on this sale")
        try:
            spend(
                db,
                customer_id=customer.id,
                staff=staff,
                amount_rupees=amount,
                session_id=None if play is None else play.id,
                now=moment,
            )
        except WalletError as exc:
            raise PosError(exc.status_code, exc.detail) from exc
    sale = PosSale(
        item_id=item.id,
        item_code=item.code,
        item_name=item.name,
        quantity=quantity,
        unit_price_rupees=rupees(item.price_rupees),
        amount_rupees=amount,
        payment_method=payment_method,
        session_id=None if play is None else play.id,
        customer_id=None if customer is None else customer.id,
        staff_user_id=staff.id,
        sold_at=moment,
    )
    db.add(sale)
    db.flush()
    station = ""
    if play is not None:
        from app.models.station import Station

        row = db.get(Station, play.station_id)
        station = "" if row is None else row.code
    record_audit(
        db,
        actor=staff,
        action="pos.sold",
        entity_type="pos_sale",
        entity_id=str(sale.id),
        detail=f"item={item.code}; qty={quantity}; amount={rupees_text(amount)}; method={payment_method.value}; station={station or 'COUNTER'}",
    )
    db.commit()
    db.refresh(sale)
    return sale


def _code(code: str) -> str:
    normalized = code.strip().upper()
    if len(normalized) < 2 or len(normalized) > 32:
        raise PosError(422, "Snack code must be 2 to 32 characters")
    if any(not (character.isalnum() or character in "-_") for character in normalized):
        raise PosError(422, "Snack code may contain letters, numbers, hyphens, and underscores")
    return normalized


def _utc(moment: datetime | None) -> datetime:
    current = moment or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)
