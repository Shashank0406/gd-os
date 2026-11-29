import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.db.session import get_db
from app.models.enums import PaymentMethod
from app.models.identity import User
from decimal import Decimal

from app.models.pricing import PriceChangeLog
from app.models.time_ledger import AccountTimeLot, TimeProduct
from app.schemas.money import rupees, rupees_text
from app.services.access import record_audit
from app.services.time_ledger import TimeLedgerError, list_products, recharge, remaining_seconds

router = APIRouter(tags=["time"])


class TimeProductOut(BaseModel):
    id: str
    code: str
    name: str
    duration_seconds: int
    price_rupees: str
    happy_hour_price_rupees: str | None
    validity: str
    validity_days: int | None


class RechargeIn(BaseModel):
    product_code: str
    payment_method: PaymentMethod


class LotOut(BaseModel):
    id: str
    product_code: str
    seconds_remaining: int
    amount_rupees: str
    payment_method: PaymentMethod
    expires_at_utc: str


def _product_out(product: TimeProduct) -> TimeProductOut:
    return TimeProductOut(
        id=str(product.id),
        code=product.code,
        name=product.name,
        duration_seconds=product.duration_seconds,
        price_rupees=rupees_text(product.price_rupees),
        happy_hour_price_rupees=None if product.happy_hour_price_rupees is None else rupees_text(product.happy_hour_price_rupees),
        validity=product.validity.value if hasattr(product.validity, "value") else str(product.validity),
        validity_days=product.validity_days,
    )


@router.get("/time-products", response_model=list[TimeProductOut])
def products(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("pricing.read")),
) -> list[TimeProductOut]:
    return [_product_out(item) for item in list_products(db)]


class TimePriceIn(BaseModel):
    price_rupees: Decimal


@router.patch("/time-products/{product_id}", response_model=TimeProductOut)
def update_time_product(
    product_id: uuid.UUID,
    body: TimePriceIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("pricing.write")),
) -> TimeProductOut:
    product = db.get(TimeProduct, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Time product not found")
    old = rupees(product.price_rupees)
    new = rupees(body.price_rupees)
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
        record_audit(
            db,
            actor=actor,
            action="pricing.time_product_updated",
            entity_type="time_product",
            entity_id=str(product.id),
            detail=f"{product.code}: {rupees_text(old)} -> {rupees_text(new)}",
        )
        db.commit()
        db.refresh(product)
    return _product_out(product)


@router.post("/customers/{customer_id}/time", response_model=LotOut, status_code=201)
def add_time(
    customer_id: uuid.UUID,
    body: RechargeIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("customers.write")),
) -> LotOut:
    try:
        lot = recharge(
            db,
            customer_id=str(customer_id),
            staff=staff,
            product_code=body.product_code,
            payment_method=body.payment_method,
        )
    except TimeLedgerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return LotOut(
        id=str(lot.id),
        product_code=lot.product_code,
        seconds_remaining=lot.seconds_remaining,
        amount_rupees=rupees_text(lot.amount_rupees),
        payment_method=lot.payment_method,
        expires_at_utc=lot.expires_at.isoformat(),
    )


def remaining_for(db: Session, customer_id) -> int:
    return remaining_seconds(db, customer_id)
