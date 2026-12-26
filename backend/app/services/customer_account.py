"""Signed-in GD account profile, password, time wallet, and order history."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.customer import Customer
from app.models.enums import WalletEntryKind
from app.models.pos import PosSale
from app.models.time_ledger import AccountTimeLot, TimeProduct
from app.models.wallet import WalletEntry
from app.schemas.money import rupees_text
from app.services.customer_email import issue_verification
from app.services.customers import (
    CustomerError,
    find_by_email,
    find_by_google_sub,
    find_by_mobile,
    normalize_email,
    normalize_mobile,
)
from app.services.time_ledger import remaining_seconds


def _utc(moment: datetime | None = None) -> datetime:
    value = moment or datetime.now(timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def update_profile(
    db: Session,
    customer: Customer,
    *,
    display_name: str | None = None,
    mobile: str | None = None,
    email: str | None = None,
    base_url: str = "",
) -> Customer:
    if display_name is not None:
        name = display_name.strip()
        if not name:
            raise CustomerError(422, "Enter a name")
        customer.display_name = name
    if mobile is not None:
        next_mobile = normalize_mobile(mobile)
        taken = find_by_mobile(db, next_mobile)
        if taken is not None and taken.id != customer.id:
            raise CustomerError(409, "That mobile number is already on another GD account")
        customer.mobile = next_mobile
    email_changed = False
    if email is not None:
        next_email = normalize_email(email)
        taken = find_by_email(db, next_email)
        if taken is not None and taken.id != customer.id:
            raise CustomerError(409, "That email is already on another GD account")
        if customer.email != next_email:
            customer.email = next_email
            customer.email_verified_at = None
            email_changed = True
    db.commit()
    db.refresh(customer)
    if email_changed:
        issue_verification(db, customer, base_url=base_url)
        db.refresh(customer)
    return customer


def change_password(
    db: Session,
    customer: Customer,
    *,
    current_password: str | None,
    new_password: str,
) -> Customer:
    if len(new_password) < 8:
        raise CustomerError(422, "Password must be at least 8 characters")
    if customer.password_hash:
        if not current_password or not verify_password(current_password, customer.password_hash):
            raise CustomerError(401, "Current password is incorrect")
    customer.password_hash = hash_password(new_password)
    db.commit()
    db.refresh(customer)
    return customer


def link_google(db: Session, customer: Customer, *, google_sub: str, email: str) -> Customer:
    if customer.google_sub and customer.google_sub != google_sub:
        raise CustomerError(409, "This account already has a different Google sign-in")
    taken = find_by_google_sub(db, google_sub)
    if taken is not None and taken.id != customer.id:
        raise CustomerError(409, "That Google account is already on another GD account")
    next_email = normalize_email(email)
    if customer.email and customer.email != next_email:
        raise CustomerError(409, "Use the Google account that matches this GD email")
    if not customer.email:
        other = find_by_email(db, next_email)
        if other is not None and other.id != customer.id:
            raise CustomerError(409, "That email is already on another GD account")
        customer.email = next_email
    customer.google_sub = google_sub
    if customer.email == next_email:
        customer.email_verified_at = customer.email_verified_at or _utc()
    db.commit()
    db.refresh(customer)
    return customer


def time_wallet(db: Session, customer: Customer, now: datetime | None = None) -> dict:
    moment = _utc(now)
    lots = list(
        db.scalars(
            select(AccountTimeLot)
            .where(AccountTimeLot.customer_id == customer.id)
            .order_by(AccountTimeLot.sold_at.desc())
        )
    )
    names = {
        row.code: row.name
        for row in db.scalars(select(TimeProduct).where(TimeProduct.code.in_({lot.product_code for lot in lots} or {""})))
    }
    active = []
    past = []
    for lot in lots:
        expires = lot.expires_at if lot.expires_at.tzinfo else lot.expires_at.replace(tzinfo=timezone.utc)
        item = {
            "id": str(lot.id),
            "product_code": lot.product_code,
            "name": names.get(lot.product_code) or lot.product_code,
            "seconds_remaining": lot.seconds_remaining,
            "amount_rupees": rupees_text(lot.amount_rupees),
            "payment_method": lot.payment_method.value,
            "sold_at_utc": lot.sold_at.isoformat(),
            "expires_at_utc": expires.isoformat(),
        }
        if lot.seconds_remaining > 0 and expires > moment:
            active.append(item)
        else:
            past.append(item)
    return {
        "remaining_seconds": remaining_seconds(db, customer.id, moment),
        "active": active,
        "past": past,
    }


def order_history(db: Session, customer: Customer) -> list[dict]:
    rows: list[dict] = []
    lots = list(db.scalars(select(AccountTimeLot).where(AccountTimeLot.customer_id == customer.id)))
    names = {
        row.code: row.name
        for row in db.scalars(select(TimeProduct).where(TimeProduct.code.in_({lot.product_code for lot in lots} or {""})))
    }
    for lot in lots:
        rows.append(
            {
                "id": str(lot.id),
                "kind": "TIME",
                "title": names.get(lot.product_code) or lot.product_code,
                "amount_rupees": rupees_text(lot.amount_rupees),
                "payment_method": lot.payment_method.value,
                "recorded_at_utc": lot.sold_at.isoformat(),
            }
        )
    entries = db.scalars(select(WalletEntry).where(WalletEntry.customer_id == customer.id))
    for entry in entries:
        title = "Wallet top-up" if entry.kind == WalletEntryKind.TOPUP else "Wallet spend"
        rows.append(
            {
                "id": str(entry.id),
                "kind": entry.kind.value,
                "title": title,
                "amount_rupees": rupees_text(entry.amount_rupees),
                "payment_method": entry.payment_method.value,
                "recorded_at_utc": entry.recorded_at.isoformat(),
            }
        )
    sales = db.scalars(select(PosSale).where(PosSale.customer_id == customer.id))
    for sale in sales:
        rows.append(
            {
                "id": str(sale.id),
                "kind": "POS",
                "title": f"{sale.item_name} × {sale.quantity}",
                "amount_rupees": rupees_text(sale.amount_rupees),
                "payment_method": sale.payment_method.value,
                "recorded_at_utc": sale.sold_at.isoformat(),
            }
        )
    rows.sort(key=lambda row: row["recorded_at_utc"], reverse=True)
    return rows
