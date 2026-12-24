import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.db.session import get_db
from app.models.enums import PaymentMethod
from app.models.identity import User
from decimal import Decimal

from app.models.time_ledger import TimeProduct
from app.schemas.money import rupees_text
from app.services.time_ledger import (
    TimeLedgerError,
    current_price,
    happy_hour_open,
    list_products,
    recharge,
    remaining_seconds,
    update_product,
)

router = APIRouter(tags=["time"])


class TimeProductOut(BaseModel):
    id: str
    code: str
    name: str
    duration_seconds: int
    price_rupees: str
    happy_hour_price_rupees: str | None
    happy_hour_days: str | None
    happy_hour_start_local: str | None
    happy_hour_end_local: str | None
    current_price_rupees: str
    happy_hour_open: bool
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


def _product_out(product: TimeProduct, db: Session) -> TimeProductOut:
    price, open_now = current_price(product, db=db)
    return TimeProductOut(
        id=str(product.id),
        code=product.code,
        name=product.name,
        duration_seconds=product.duration_seconds,
        price_rupees=rupees_text(product.price_rupees),
        happy_hour_price_rupees=None if product.happy_hour_price_rupees is None else rupees_text(product.happy_hour_price_rupees),
        happy_hour_days=product.happy_hour_days,
        happy_hour_start_local=None if product.happy_hour_start_local is None else product.happy_hour_start_local.strftime("%H:%M"),
        happy_hour_end_local=None if product.happy_hour_end_local is None else product.happy_hour_end_local.strftime("%H:%M"),
        current_price_rupees=rupees_text(price),
        happy_hour_open=open_now,
        validity=product.validity.value if hasattr(product.validity, "value") else str(product.validity),
        validity_days=product.validity_days,
    )


@router.get("/time-products", response_model=list[TimeProductOut])
def products(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("pricing.read")),
) -> list[TimeProductOut]:
    return [_product_out(item, db) for item in list_products(db)]


class TimePriceIn(BaseModel):
    price_rupees: Decimal | None = None
    happy_hour_price_rupees: Decimal | None = None
    happy_hour_days: str | None = None
    happy_hour_start_local: str | None = None
    happy_hour_end_local: str | None = None


@router.patch("/time-products/{product_id}", response_model=TimeProductOut)
def update_time_product(
    product_id: uuid.UUID,
    body: TimePriceIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("pricing.write")),
) -> TimeProductOut:
    try:
        product = update_product(
            db,
            actor=actor,
            product_id=product_id,
            price_rupees=body.price_rupees,
            happy_hour_price_rupees=body.happy_hour_price_rupees,
            happy_hour_days=body.happy_hour_days,
            happy_hour_start_local=body.happy_hour_start_local,
            happy_hour_end_local=body.happy_hour_end_local,
            fields=set(body.model_fields_set),
        )
    except TimeLedgerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _product_out(product, db)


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
