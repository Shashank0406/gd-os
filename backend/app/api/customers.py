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
from app.services.customer_email import issue_verification, verification_required, verify_email_token
from app.services.customers import (
    CustomerError,
    find_by_email,
    find_for_login,
    refuse_walk_in,
    register_customer,
    search_customers,
    sign_in_with_google,
)
from app.services.google_auth import google_configured, verify_google_id_token
from app.services.mail import smtp_configured

router = APIRouter(prefix="/customers", tags=["customers"])


class CustomerOut(BaseModel):
    id: str
    username: str | None
    display_name: str
    mobile: str
    email: str | None = None
    email_verified: bool = False
    has_password: bool
    has_google: bool = False
    membership_name: str | None = None
    membership_ends_at_utc: str | None = None
    membership_pc_hourly_rate_rupees: str | None = None
    membership_ps5_hourly_rate_rupees: str | None = None
    membership_sim_hourly_rate_rupees: str | None = None
    wallet_balance_rupees: str = "0.00"
    pc_time_remaining_seconds: int = 0
    created_at_utc: str | None = None


class CustomerAuthOut(BaseModel):
    access_token: str | None = None
    token_type: str | None = None
    expires_in: int | None = None
    customer: CustomerOut | None = None
    needs_verification: bool = False
    email: str | None = None
    needs_mobile: bool = False


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=200)
    display_name: str = Field(min_length=1, max_length=80)
    mobile: str = Field(min_length=10, max_length=16)
    email: str | None = Field(default=None, max_length=254)


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=200)


class GoogleIn(BaseModel):
    id_token: str = Field(min_length=20, max_length=4096)
    mobile: str | None = Field(default=None, max_length=16)


class VerifyIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ResendIn(BaseModel):
    email: str = Field(min_length=5, max_length=254)


class AuthOptionsOut(BaseModel):
    google: bool
    google_client_id: str
    email_verification: bool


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
        email=customer.email,
        email_verified=customer.email_verified_at is not None,
        has_password=customer.password_hash is not None,
        has_google=customer.google_sub is not None,
        membership_name=None if membership is None else membership.plan_name,
        membership_ends_at_utc=None if ends is None else ends.isoformat(),
        membership_pc_hourly_rate_rupees=None if membership is None else rupees_text(membership.pc_hourly_rate_rupees),
        membership_ps5_hourly_rate_rupees=None if membership is None else rupees_text(membership.ps5_hourly_rate_rupees),
        membership_sim_hourly_rate_rupees=None if membership is None else rupees_text(membership.sim_hourly_rate_rupees),
        wallet_balance_rupees=rupees_text(customer.wallet_balance_rupees),
        pc_time_remaining_seconds=_pc_time(db, customer.id),
        created_at_utc=None if customer.created_at is None else customer.created_at.isoformat(),
    )


def _auth(db: Session, customer: Customer) -> CustomerAuthOut:
    token, expires_in = create_access_token(customer.id, kind="customer")
    return CustomerAuthOut(access_token=token, token_type="bearer", expires_in=expires_in, customer=_out(db, customer))


def _base_url(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-host")
    if forwarded:
        proto = request.headers.get("x-forwarded-proto") or request.url.scheme
        return f"{proto}://{forwarded.split(',')[0].strip()}"
    return str(request.base_url).rstrip("/")


@router.get("/auth-options", response_model=AuthOptionsOut)
def auth_options() -> AuthOptionsOut:
    from app.core.config import get_settings

    return AuthOptionsOut(
        google=google_configured(),
        google_client_id=get_settings().google_client_id.strip(),
        email_verification=smtp_configured(),
    )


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
            email=body.email,
        )
        if customer.email and customer.email_verified_at is None:
            issue_verification(db, customer, base_url=_base_url(request))
            if verification_required(customer):
                return CustomerAuthOut(needs_verification=True, email=customer.email)
    except CustomerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Could not send the verification email") from exc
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
    if verification_required(customer):
        raise HTTPException(status_code=403, detail="Verify your email before signing in")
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


@router.post("/google", response_model=CustomerAuthOut)
def google_login(body: GoogleIn, request: Request, db: Session = Depends(get_db)) -> CustomerAuthOut:
    client_key = f"customer-google:{_client(request)}"
    login_limiter.check(client_key)
    try:
        profile = verify_google_id_token(body.id_token)
        customer = sign_in_with_google(
            db,
            google_sub=profile["sub"],
            email=profile["email"],
            display_name=profile["name"],
            mobile=body.mobile,
        )
    except CustomerError as exc:
        if exc.status_code == 409 and not body.mobile:
            return CustomerAuthOut(needs_mobile=True, email=profile["email"])
        login_limiter.record_failure(client_key)
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    record_audit(
        db,
        actor=None,
        action="customer.google_login",
        entity_type="customer",
        entity_id=str(customer.id),
        detail=f"email={customer.email or ''}",
        ip_address=_client(request),
    )
    db.commit()
    return _auth(db, customer)


@router.post("/verify-email", response_model=CustomerAuthOut)
def verify_email(body: VerifyIn, db: Session = Depends(get_db)) -> CustomerAuthOut:
    try:
        customer = verify_email_token(db, body.token)
    except CustomerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _auth(db, customer)


@router.post("/verify-email/resend")
def resend_verification(body: ResendIn, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        customer = find_by_email(db, body.email)
        if customer is not None and verification_required(customer):
            issue_verification(db, customer, base_url=_base_url(request))
    except CustomerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Could not send the verification email") from exc
    return {"status": "ok"}


@router.get("/me", response_model=CustomerOut)
def me(db: Session = Depends(get_db), customer: Customer = Depends(get_current_customer)) -> CustomerOut:
    return _out(db, customer)


class ProfileIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    mobile: str | None = Field(default=None, min_length=10, max_length=16)
    email: str | None = Field(default=None, max_length=254)


class PasswordIn(BaseModel):
    current_password: str | None = Field(default=None, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class TimeLotOut(BaseModel):
    id: str
    product_code: str
    name: str
    seconds_remaining: int
    amount_rupees: str
    payment_method: str
    sold_at_utc: str
    expires_at_utc: str


class TimeWalletOut(BaseModel):
    remaining_seconds: int
    active: list[TimeLotOut]
    past: list[TimeLotOut]


class OrderOut(BaseModel):
    id: str
    kind: str
    title: str
    amount_rupees: str
    payment_method: str
    recorded_at_utc: str


@router.patch("/me", response_model=CustomerOut)
def update_me(
    body: ProfileIn,
    request: Request,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> CustomerOut:
    from app.services.customer_account import update_profile

    try:
        updated = update_profile(
            db,
            customer,
            display_name=body.display_name,
            mobile=body.mobile,
            email=body.email,
            base_url=_base_url(request),
        )
    except CustomerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Could not send the verification email") from exc
    return _out(db, updated)


@router.post("/me/password", response_model=CustomerOut)
def update_password(
    body: PasswordIn,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> CustomerOut:
    from app.services.customer_account import change_password

    try:
        updated = change_password(
            db,
            customer,
            current_password=body.current_password,
            new_password=body.new_password,
        )
    except CustomerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _out(db, updated)


@router.get("/me/time", response_model=TimeWalletOut)
def my_time(db: Session = Depends(get_db), customer: Customer = Depends(get_current_customer)) -> TimeWalletOut:
    from app.services.customer_account import time_wallet

    return TimeWalletOut.model_validate(time_wallet(db, customer))


@router.get("/me/orders", response_model=list[OrderOut])
def my_orders(db: Session = Depends(get_db), customer: Customer = Depends(get_current_customer)) -> list[OrderOut]:
    from app.services.customer_account import order_history

    return [OrderOut.model_validate(row) for row in order_history(db, customer)]


class LinkGoogleIn(BaseModel):
    id_token: str = Field(min_length=20, max_length=4096)


@router.post("/me/google", response_model=CustomerOut)
def link_my_google(
    body: LinkGoogleIn,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> CustomerOut:
    from app.services.customer_account import link_google

    try:
        profile = verify_google_id_token(body.id_token)
        updated = link_google(db, customer, google_sub=profile["sub"], email=profile["email"])
    except CustomerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _out(db, updated)


@router.post("/me/verify-email/resend")
def resend_my_verification(
    request: Request,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> dict[str, str]:
    try:
        if verification_required(customer):
            issue_verification(db, customer, base_url=_base_url(request))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Could not send the verification email") from exc
    return {"status": "ok"}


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


@router.post("", response_model=CustomerOut)
def create_walk_in(
    body: WalkInIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("customers.write")),
) -> CustomerOut:
    try:
        refuse_walk_in()
    except CustomerError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    raise HTTPException(status_code=422, detail="Create a GD account with a username and password")


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"
