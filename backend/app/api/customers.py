import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_customer, require_permission
from app.core.login_limit import login_limiter
from app.core.security import create_access_token, dummy_password_hash, verify_password
from app.db.session import get_db
from app.models.customer import Customer
from app.models.enums import PaymentMethod
from app.models.identity import User
from app.services.access import record_audit
from app.services.customers import CustomerError, find_for_login, register_customer, register_walk_in, search_customers

router = APIRouter(prefix="/customers", tags=["customers"])


class CustomerOut(BaseModel):
    id: str
    username: str | None
    display_name: str
    mobile: str
    has_password: bool
    membership_name: str | None = None
    membership_ends_at_utc: str | None = None
    membership_pc_hourly_rate_rupees: str | None = None
    membership_ps5_hourly_rate_rupees: str | None = None
    membership_sim_hourly_rate_rupees: str | None = None
    wallet_balance_rupees: str = "0.00"
    pc_time_remaining_seconds: int = 0


class CustomerAuthOut(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    customer: CustomerOut


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=200)
    display_name: str = Field(min_length=1, max_length=80)
    mobile: str = Field(min_length=10, max_length=16)


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=200)


class WalkInIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    mobile: str = Field(min_length=10, max_length=16)
    username: str | None = None
    password: str | None = None


def _pc_time(db: Session, customer_id) -> int:
    from app.services.time_ledger import remaining_seconds

    return remaining_seconds(db, customer_id)


def _out(db: Session, customer: Customer) -> CustomerOut:
    from app.schemas.money import rupees_text
    from app.services.memberships import active_membership, coverage_end

    membership = active_membership(db, customer.id)
    horizon = coverage_end(db, customer.id)
    ends = None if horizon is None else horizon.ends_at
    return CustomerOut(
        id=str(customer.id),
        username=customer.username,
        display_name=customer.display_name,
        mobile=customer.mobile,
        has_password=customer.password_hash is not None,
        membership_name=None if membership is None else membership.plan_name,
        membership_ends_at_utc=None if ends is None else ends.isoformat(),
        membership_pc_hourly_rate_rupees=None if membership is None else rupees_text(membership.pc_hourly_rate_rupees),
        membership_ps5_hourly_rate_rupees=None if membership is None else rupees_text(membership.ps5_hourly_rate_rupees),
        membership_sim_hourly_rate_rupees=None if membership is None else rupees_text(membership.sim_hourly_rate_rupees),
        wallet_balance_rupees=rupees_text(customer.wallet_balance_rupees),
        pc_time_remaining_seconds=_pc_time(db, customer.id),
    )


def _auth(db: Session, customer: Customer) -> CustomerAuthOut:
    token, expires_in = create_access_token(customer.id, kind="customer")
    return CustomerAuthOut(access_token=token, token_type="bearer", expires_in=expires_in, customer=_out(db, customer))


@router.post("/register", response_model=CustomerAuthOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)) -> CustomerAuthOut:
    client_key = f"customer-register:{_client(request)}"
    login_limiter.check(client_key)
    login_limiter.record_failure(client_key)
    try:
        customer = register_customer(
            db,
            username=body.username,
            password=body.password,
            display_name=body.display_name,
            mobile=body.mobile,
        )
    except CustomerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _auth(db, customer)


@router.post("/login", response_model=CustomerAuthOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)) -> CustomerAuthOut:
    client_key = f"customer-login:{_client(request)}"
    login_limiter.check(client_key)
    customer = find_for_login(db, body.username)
    password_hash = customer.password_hash if customer and customer.password_hash else dummy_password_hash()
    if customer is None or customer.password_hash is None or not verify_password(body.password, password_hash):
        login_limiter.record_failure(client_key)
        record_audit(
            db,
            actor=None,
            action="customer.login_failed",
            entity_type="customer",
            entity_id=None if customer is None else str(customer.id),
            detail=f"username={body.username.strip().lower()}",
            ip_address=_client(request),
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token_body = _auth(db, customer)
    record_audit(
        db,
        actor=None,
        action="customer.login_succeeded",
        entity_type="customer",
        entity_id=str(customer.id),
        detail=f"username={customer.username}",
        ip_address=_client(request),
    )
    db.commit()
    return token_body


@router.get("/me", response_model=CustomerOut)
def me(db: Session = Depends(get_db), customer: Customer = Depends(get_current_customer)) -> CustomerOut:
    return _out(db, customer)


@router.get("/search", response_model=list[CustomerOut])
def search(
    q: str | None = Query(default=None, min_length=2, max_length=80),
    mobile: str | None = Query(default=None, min_length=2, max_length=16),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("customers.read")),
) -> list[CustomerOut]:
    needle = (q or mobile or "").strip()
    if len(needle) < 2:
        raise HTTPException(status_code=422, detail="Enter a mobile number, name, or username")
    try:
        rows = search_customers(db, needle)
    except CustomerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return [_out(db, row) for row in rows]


class WalletTopUpIn(BaseModel):
    amount_rupees: str
    payment_method: PaymentMethod


@router.post("/{customer_id}/wallet", response_model=CustomerOut)
def top_up_wallet(
    customer_id: uuid.UUID,
    body: WalletTopUpIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("customers.write")),
) -> CustomerOut:
    from app.services.wallet import WalletError, top_up

    try:
        customer = top_up(
            db,
            customer_id=str(customer_id),
            staff=staff,
            amount_rupees=body.amount_rupees,
            payment_method=body.payment_method,
        )
    except WalletError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _out(db, customer)


@router.post("", response_model=CustomerOut, status_code=201)
def create_walk_in(
    body: WalkInIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("customers.write")),
) -> CustomerOut:
    try:
        customer = register_walk_in(
            db,
            display_name=body.display_name,
            mobile=body.mobile,
            username=body.username,
            password=body.password,
            actor=actor,
        )
    except CustomerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _out(db, customer)


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"
