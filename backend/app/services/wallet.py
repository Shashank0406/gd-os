"""Customer wallet. Cash in is takings. Spending on a session is not a second sale."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.enums import PaymentMethod, WalletEntryKind
from app.models.identity import User
from app.models.wallet import WalletEntry
from app.schemas.money import rupees, rupees_text
from app.services.access import record_audit

CASH_IN = {PaymentMethod.CASH, PaymentMethod.UPI, PaymentMethod.CARD}
ZERO = Decimal("0.00")


class WalletError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def top_up(
    db: Session,
    *,
    customer_id: str,
    staff: User,
    amount_rupees,
    payment_method: PaymentMethod,
    now: datetime | None = None,
) -> Customer:
    moment = _utc(now)
    if payment_method not in CASH_IN:
        raise WalletError(422, "Choose cash, UPI, or card for the top-up")
    amount = rupees(amount_rupees)
    if amount <= ZERO:
        raise WalletError(422, "Top-up must be greater than zero")
    customer = db.get(Customer, customer_id)
    if customer is None or not customer.is_active:
        raise WalletError(404, "Customer not found")
    customer.wallet_balance_rupees = rupees(customer.wallet_balance_rupees) + amount
    db.add(
        WalletEntry(
            customer_id=customer.id,
            kind=WalletEntryKind.TOPUP,
            amount_rupees=amount,
            payment_method=payment_method,
            staff_user_id=staff.id,
            recorded_at=moment,
        )
    )
    record_audit(
        db,
        actor=staff,
        action="wallet.topped_up",
        entity_type="customer",
        entity_id=str(customer.id),
        detail=f"amount={rupees_text(amount)}; method={payment_method.value}; balance={rupees_text(customer.wallet_balance_rupees)}",
    )
    db.commit()
    db.refresh(customer)
    return customer


def spend(
    db: Session,
    *,
    customer_id,
    staff: User,
    amount_rupees,
    session_id,
    now: datetime | None = None,
) -> None:
    moment = _utc(now)
    amount = rupees(amount_rupees)
    if amount <= ZERO:
        return
    if customer_id is None:
        raise WalletError(422, "Wallet is only for a customer account")
    customer = db.get(Customer, customer_id)
    if customer is None or not customer.is_active:
        raise WalletError(404, "Customer not found")
    balance = rupees(customer.wallet_balance_rupees)
    if balance < amount:
        raise WalletError(409, "Wallet does not cover this amount")
    customer.wallet_balance_rupees = balance - amount
    db.add(
        WalletEntry(
            customer_id=customer.id,
            kind=WalletEntryKind.SPEND,
            amount_rupees=amount,
            payment_method=PaymentMethod.WALLET,
            session_id=session_id,
            staff_user_id=staff.id,
            recorded_at=moment,
        )
    )


def _utc(moment: datetime | None) -> datetime:
    current = moment or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)
