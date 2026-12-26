"""Customer registration and username login. Play needs a GD account."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.customer import Customer
from app.models.identity import User
from app.services.access import record_audit


class CustomerError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def normalize_mobile(value: str) -> str:
    digits = "".join(character for character in value if character.isdigit())
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    if digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise CustomerError(422, "Enter a 10-digit Indian mobile number")
    return digits


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if len(email) < 5 or len(email) > 254 or "@" not in email or email.startswith("@") or email.endswith("@"):
        raise CustomerError(422, "Enter a valid email address")
    local, _, domain = email.partition("@")
    if not local or "." not in domain or " " in email:
        raise CustomerError(422, "Enter a valid email address")
    return email


def normalize_username(value: str) -> str:
    normalized = value.strip().lower()
    if len(normalized) < 3 or len(normalized) > 32:
        raise CustomerError(422, "Username must be 3 to 32 characters")
    if any(not (character.isalnum() or character in "._-") for character in normalized):
        raise CustomerError(422, "Username may contain letters, numbers, dots, underscores, and hyphens")
    return normalized


def register_customer(
    session: Session,
    *,
    username: str,
    password: str,
    display_name: str,
    mobile: str,
    email: str | None = None,
    actor: User | None = None,
) -> Customer:
    if len(password) < 8:
        raise CustomerError(422, "Password must be at least 8 characters")
    return _insert_customer(
        session,
        username=normalize_username(username),
        password=password,
        display_name=display_name,
        mobile=normalize_mobile(mobile),
        email=None if not email else normalize_email(email),
        actor=actor,
    )


def can_sign_in(customer: Customer) -> bool:
    return bool(customer.username and (customer.password_hash or customer.google_sub))


def refuse_walk_in() -> None:
    raise CustomerError(422, "Create a GD account with a username and password")


def find_by_mobile(session: Session, mobile: str) -> Customer | None:
    return session.scalar(select(Customer).where(Customer.mobile == normalize_mobile(mobile)))


def search_customers(session: Session, query: str) -> list[Customer]:
    needle = query.strip()
    if len(needle) < 2:
        raise CustomerError(422, "Enter at least two characters")
    digits = "".join(character for character in needle if character.isdigit())
    if len(digits) >= 10:
        try:
            match = find_by_mobile(session, needle)
        except CustomerError:
            return []
        if match is None or not can_sign_in(match):
            return []
        return [match]
    pattern = f"%{needle}%"
    return list(
        session.scalars(
            select(Customer)
            .where(
                Customer.is_active.is_(True),
                Customer.username.is_not(None),
                or_(Customer.password_hash.is_not(None), Customer.google_sub.is_not(None)),
                or_(Customer.display_name.ilike(pattern), Customer.username.ilike(pattern)),
            )
            .order_by(Customer.display_name)
            .limit(8)
        )
    )


def find_for_login(session: Session, username: str) -> Customer | None:
    normalized = username.strip().lower()
    if "@" in normalized:
        return session.scalar(select(Customer).where(Customer.email == normalized, Customer.is_active.is_(True)))
    return session.scalar(select(Customer).where(Customer.username == normalized, Customer.is_active.is_(True)))


def find_by_email(session: Session, email: str) -> Customer | None:
    return session.scalar(select(Customer).where(Customer.email == normalize_email(email)))


def find_by_google_sub(session: Session, google_sub: str) -> Customer | None:
    return session.scalar(select(Customer).where(Customer.google_sub == google_sub, Customer.is_active.is_(True)))


def unique_username(session: Session, seed: str) -> str:
    base = "".join(character for character in seed.strip().lower() if character.isalnum() or character in "._-")[:24]
    if len(base) < 3:
        base = "player"
    candidate = base
    suffix = 1
    while session.scalar(select(Customer.id).where(Customer.username == candidate)) is not None:
        suffix += 1
        candidate = f"{base[:28]}{suffix}"
    return candidate


def _insert_customer(
    session: Session,
    *,
    username: str | None,
    password: str | None,
    display_name: str,
    mobile: str,
    actor: User | None,
    email: str | None = None,
    google_sub: str | None = None,
    email_verified: bool = False,
) -> Customer:
    from datetime import datetime, timezone

    name = display_name.strip()
    if not name:
        raise CustomerError(422, "Name is required")
    clauses = [Customer.mobile == mobile]
    if username:
        clauses.append(Customer.username == username)
    if email:
        clauses.append(Customer.email == email)
    if google_sub:
        clauses.append(Customer.google_sub == google_sub)
    existing = session.scalar(select(Customer.id).where(or_(*clauses)))
    if existing is not None:
        raise CustomerError(409, "A customer with that mobile number, username, or email already exists")
    customer = Customer(
        username=username,
        display_name=name,
        mobile=mobile,
        password_hash=hash_password(password) if password else None,
        email=email,
        email_verified_at=datetime.now(timezone.utc) if email_verified and email else None,
        google_sub=google_sub,
        is_active=True,
        created_by_user_id=None if actor is None else actor.id,
    )
    session.add(customer)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="customer.registered",
        entity_type="customer",
        entity_id=str(customer.id),
        detail=f"username={customer.username or ''}; mobile={customer.mobile}",
    )
    session.commit()
    session.refresh(customer)
    return customer


def sign_in_with_google(
    session: Session,
    *,
    google_sub: str,
    email: str,
    display_name: str,
    mobile: str | None = None,
) -> Customer:
    from datetime import datetime, timezone

    customer = find_by_google_sub(session, google_sub)
    if customer is None:
        existing = find_by_email(session, email)
        if existing is not None:
            if not existing.is_active:
                raise CustomerError(401, "Google sign-in failed")
            existing.google_sub = google_sub
            existing.email_verified_at = existing.email_verified_at or datetime.now(timezone.utc)
            session.commit()
            session.refresh(existing)
            return existing
        if not mobile:
            raise CustomerError(409, "Enter your mobile number to finish Google sign-in")
        return _insert_customer(
            session,
            username=unique_username(session, email.split("@")[0]),
            password=None,
            display_name=display_name,
            mobile=normalize_mobile(mobile),
            email=normalize_email(email),
            google_sub=google_sub,
            email_verified=True,
            actor=None,
        )
    return customer
