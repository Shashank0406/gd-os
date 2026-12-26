"""Email verification tokens for GD accounts."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.customer import Customer
from app.models.customer_email_token import CustomerEmailToken
from app.services.customers import CustomerError
from app.services.mail import send_email, smtp_configured

TOKEN_HOURS = 24


def verification_required(customer: Customer) -> bool:
    return bool(smtp_configured() and customer.email and customer.email_verified_at is None)


def issue_verification(session: Session, customer: Customer, *, base_url: str) -> str | None:
    if not customer.email or customer.email_verified_at is not None:
        return None
    if not smtp_configured():
        customer.email_verified_at = datetime.now(timezone.utc)
        session.commit()
        return None
    raw = secrets.token_urlsafe(32)
    session.add(
        CustomerEmailToken(
            customer_id=customer.id,
            token_hash=_hash(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS),
        )
    )
    session.commit()
    root = (get_settings().public_base_url or base_url).rstrip("/")
    link = f"{root}/verify-email?token={raw}"
    send_email(
        to_address=customer.email,
        subject="Verify your GD account email",
        body=f"Open this link to verify your GD account:\n\n{link}\n\nThis link expires in {TOKEN_HOURS} hours.",
    )
    return raw


def verify_email_token(session: Session, token: str) -> Customer:
    row = session.scalar(select(CustomerEmailToken).where(CustomerEmailToken.token_hash == _hash(token.strip())))
    now = datetime.now(timezone.utc)
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise CustomerError(400, "That verification link is invalid or expired")
    customer = session.get(Customer, row.customer_id)
    if customer is None or not customer.is_active:
        raise CustomerError(400, "That verification link is invalid or expired")
    row.used_at = now
    customer.email_verified_at = now
    session.commit()
    session.refresh(customer)
    return customer


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
