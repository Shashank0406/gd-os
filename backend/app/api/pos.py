import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.db.session import get_db
from app.models.enums import PaymentMethod, PosCategory
from app.models.identity import User
from app.models.pos import PosItem, PosSale
from app.schemas.money import rupees_text
from app.services.access import permissions_for
from app.services.pos import PosError, create_item, list_items, sell_item, update_item

router = APIRouter(prefix="/pos", tags=["pos"])


class PosItemOut(BaseModel):
    id: str
    code: str
    name: str
    category: PosCategory
    price_rupees: str
    is_active: bool
    sort_order: int


class PosItemIn(BaseModel):
    code: str
    name: str
    category: PosCategory
    price_rupees: str
    sort_order: int = 0


class PosItemPatch(BaseModel):
    name: str | None = None
    category: PosCategory | None = None
    price_rupees: str | None = None
    is_active: bool | None = None


class PosSaleIn(BaseModel):
    item_code: str
    quantity: int = 1
    payment_method: PaymentMethod
    session_id: uuid.UUID | None = None
    customer_id: uuid.UUID | None = None


class PosSaleOut(BaseModel):
    id: str
    item_code: str
    item_name: str
    quantity: int
    unit_price_rupees: str
    amount_rupees: str
    payment_method: PaymentMethod
    session_id: str | None
    customer_id: str | None


def _item_out(item: PosItem) -> PosItemOut:
    return PosItemOut(
        id=str(item.id),
        code=item.code,
        name=item.name,
        category=item.category,
        price_rupees=rupees_text(item.price_rupees),
        is_active=item.is_active,
        sort_order=item.sort_order,
    )


def _sale_out(sale: PosSale) -> PosSaleOut:
    return PosSaleOut(
        id=str(sale.id),
        item_code=sale.item_code,
        item_name=sale.item_name,
        quantity=sale.quantity,
        unit_price_rupees=rupees_text(sale.unit_price_rupees),
        amount_rupees=rupees_text(sale.amount_rupees),
        payment_method=sale.payment_method,
        session_id=None if sale.session_id is None else str(sale.session_id),
        customer_id=None if sale.customer_id is None else str(sale.customer_id),
    )


def _call(action):
    try:
        return action()
    except PosError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/items", response_model=list[PosItemOut])
def items(
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("pricing.read")),
) -> list[PosItemOut]:
    hidden = "pricing.write" in permissions_for(db, staff)
    return [_item_out(item) for item in list_items(db, include_hidden=hidden)]


@router.post("/items", response_model=PosItemOut, status_code=201)
def add_item(
    body: PosItemIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("pricing.write")),
) -> PosItemOut:
    item = _call(
        lambda: create_item(
            db,
            actor=staff,
            code=body.code,
            name=body.name,
            category=body.category,
            price_rupees=body.price_rupees,
            sort_order=body.sort_order,
        )
    )
    return _item_out(item)


@router.patch("/items/{item_id}", response_model=PosItemOut)
def patch_item(
    item_id: uuid.UUID,
    body: PosItemPatch,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("pricing.write")),
) -> PosItemOut:
    item = _call(
        lambda: update_item(
            db,
            actor=staff,
            item_id=item_id,
            name=body.name,
            price_rupees=body.price_rupees,
            is_active=body.is_active,
            category=body.category,
        )
    )
    return _item_out(item)


@router.post("/sales", response_model=PosSaleOut, status_code=201)
def sell(
    body: PosSaleIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> PosSaleOut:
    sale = _call(
        lambda: sell_item(
            db,
            staff=staff,
            item_code=body.item_code,
            quantity=body.quantity,
            payment_method=body.payment_method,
            session_id=None if body.session_id is None else str(body.session_id),
            customer_id=None if body.customer_id is None else str(body.customer_id),
        )
    )
    return _sale_out(sale)
