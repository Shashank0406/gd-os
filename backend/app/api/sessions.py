import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_customer, require_permission
from app.db.session import get_db
from app.models.customer import Customer
from app.models.enums import BillingMode, PaymentMethod, SessionStatus
from app.models.identity import User
from app.models.play_session import Payment, PlaySession
from app.models.station import Station
from app.schemas.money import rupees, rupees_text
from app.services.cafe_clock import cafe_zone
from app.services.sessions import (
    SessionError,
    amount_due_at,
    end_session,
    extend_session,
    move_session,
    lock_session_screen,
    pause_session,
    played_seconds,
    resume_session,
    set_player_message,
    set_session_player,
    start_session,
    unlock_session_screen,
)

router = APIRouter(prefix="/sessions", tags=["sessions"])


class StartIn(BaseModel):
    station_code: str
    billing_mode: BillingMode
    customer_id: uuid.UUID | None = None
    guest_label: str | None = None
    package_code: str | None = None
    duration_seconds: int | None = None
    payment_method: PaymentMethod | None = None
    reservation_id: uuid.UUID | None = None


class ExtendIn(BaseModel):
    duration_seconds: int
    payment_method: PaymentMethod | None = None


class EndIn(BaseModel):
    payment_method: PaymentMethod | None = None


class MoveIn(BaseModel):
    station_code: str


class MessageIn(BaseModel):
    text: str | None = None


class PlayerIn(BaseModel):
    customer_id: uuid.UUID | None = None
    guest_label: str | None = None


class PaymentLine(BaseModel):
    method: PaymentMethod
    amount_rupees: str


class ReceiptOut(BaseModel):
    id: str
    station_code: str
    holder_name: str
    billing_mode: BillingMode
    hourly_rate_rupees: str
    package_code: str | None
    started_at_local: str
    ended_at_local: str
    final_amount_rupees: str
    amount_paid_rupees: str
    payments: list[PaymentLine]


class DueOut(BaseModel):
    final_amount_rupees: str
    amount_paid_rupees: str
    balance_rupees: str
    as_of_local: str


class MineOut(BaseModel):
    station_code: str
    billing_mode: BillingMode
    hourly_rate_rupees: str
    billing_increment_seconds: int
    minimum_duration_seconds: int
    package_code: str | None
    package_price_rupees: str | None
    purchased_seconds: int
    remaining_seconds: int | None
    paused: bool
    pause_seconds: int
    paused_at_utc: str | None
    started_at_utc: str
    started_at_local: str
    final_amount_rupees: str
    amount_paid_rupees: str
    balance_rupees: str


class SessionOut(BaseModel):
    id: str
    station_code: str
    customer_id: str | None = None
    holder_name: str
    guest_label: str | None
    status: SessionStatus
    billing_mode: BillingMode
    hourly_rate_rupees: str
    billing_increment_seconds: int
    minimum_duration_seconds: int
    package_code: str | None
    package_price_rupees: str | None
    purchased_seconds: int
    remaining_seconds: int | None
    paused: bool
    pause_seconds: int
    paused_at_utc: str | None
    screen_locked: bool
    player_locked: bool = False
    player_logged_in: bool = False
    clock_started: bool = False
    launched_app: str | None = None
    player_message: str | None
    final_amount_rupees: str | None
    amount_paid_rupees: str
    balance_rupees: str
    started_at_utc: str
    started_at_local: str
    ended_at_utc: str | None
    wallet_balance_rupees: str | None = None


def _local(moment: datetime) -> str:
    return moment.astimezone(cafe_zone()).isoformat()


def _holder_name(db: Session, play: PlaySession) -> str:
    if play.guest_label:
        return play.guest_label
    customer = db.get(Customer, play.customer_id) if play.customer_id else None
    return "" if customer is None else customer.display_name


def _out(db: Session, play: PlaySession) -> SessionOut:
    station = db.get(Station, play.station_id)
    holder_customer = db.get(Customer, play.customer_id) if play.customer_id else None
    customer_wallet = None if holder_customer is None else holder_customer.wallet_balance_rupees
    paid = db.scalars(select(Payment.amount_rupees).where(Payment.session_id == play.id))
    paid_total = sum(paid, 0)
    moment = datetime.now(timezone.utc)
    from app.services.time_ledger import session_remaining_seconds

    remaining = session_remaining_seconds(db, play, moment)
    if play.status == SessionStatus.ACTIVE:
        quote = _due_amounts(db, play, moment)
        paid_text = quote.amount_paid_rupees
        balance_text = quote.balance_rupees
    else:
        paid_text = rupees_text(paid_total)
        stored = play.final_amount_rupees
        leftover = rupees(0) if stored is None else rupees(stored - paid_total)
        if leftover < 0:
            leftover = rupees(0)
        balance_text = rupees_text(leftover)
    return SessionOut(
        id=str(play.id),
        station_code="" if station is None else station.code,
        customer_id=None if play.customer_id is None else str(play.customer_id),
        holder_name=_holder_name(db, play),
        guest_label=play.guest_label,
        status=play.status,
        billing_mode=play.billing_mode,
        hourly_rate_rupees=rupees_text(play.hourly_rate_rupees),
        billing_increment_seconds=play.billing_increment_seconds,
        minimum_duration_seconds=play.minimum_duration_seconds,
        package_code=play.package_code,
        package_price_rupees=None if play.package_price_rupees is None else rupees_text(play.package_price_rupees),
        purchased_seconds=play.purchased_seconds,
        remaining_seconds=remaining,
        paused=play.paused_at is not None,
        pause_seconds=play.pause_seconds or 0,
        paused_at_utc=None if play.paused_at is None else play.paused_at.isoformat(),
        screen_locked=bool(play.screen_locked),
        player_locked=bool(play.player_locked),
        player_logged_in=play.player_logged_in_at is not None,
        clock_started=play.clock_started_at is not None,
        launched_app=play.launched_app,
        player_message=play.player_message,
        final_amount_rupees=None if play.final_amount_rupees is None else rupees_text(play.final_amount_rupees),
        amount_paid_rupees=paid_text,
        balance_rupees=balance_text,
        started_at_utc=play.started_at.isoformat(),
        started_at_local=_local(play.started_at),
        ended_at_utc=None if play.ended_at is None else play.ended_at.isoformat(),
        wallet_balance_rupees=None if customer_wallet is None else rupees_text(customer_wallet),
    )


def _call(db: Session, action):
    try:
        return action()
    except SessionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/active", response_model=list[SessionOut])
def list_active(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("sessions.read")),
) -> list[SessionOut]:
    from app.services.time_ledger import start_ready_clocks

    rows = list(db.scalars(select(PlaySession).where(PlaySession.status == SessionStatus.ACTIVE).order_by(PlaySession.started_at)))
    started = False
    for play in rows:
        if play.customer_id is not None and play.player_logged_in_at is not None and play.clock_started_at is None:
            start_ready_clocks(db, play.customer_id)
            started = True
    if started:
        db.commit()
        for play in rows:
            db.refresh(play)
    return [_out(db, play) for play in rows]


@router.post("", response_model=SessionOut, status_code=201)
def start(
    body: StartIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> SessionOut:
    play = _call(
        db,
        lambda: start_session(
            db,
            station_code=body.station_code,
            staff=staff,
            billing_mode=body.billing_mode,
            customer_id=None if body.customer_id is None else str(body.customer_id),
            guest_label=body.guest_label,
            package_code=body.package_code,
            duration_seconds=body.duration_seconds,
            payment_method=body.payment_method,
            reservation_id=None if body.reservation_id is None else str(body.reservation_id),
        ),
    )
    return _out(db, play)


@router.get("/mine", response_model=MineOut)
def my_session(
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> MineOut:
    play = db.scalar(
        select(PlaySession).where(
            PlaySession.customer_id == customer.id,
            PlaySession.status == SessionStatus.ACTIVE,
        )
    )
    if play is None:
        raise HTTPException(status_code=404, detail="No active session")
    station = db.get(Station, play.station_id)
    moment = datetime.now(timezone.utc)
    from app.services.time_ledger import session_remaining_seconds

    remaining = session_remaining_seconds(db, play, moment)
    quote = _due_amounts(db, play, moment)
    return MineOut(
        station_code="" if station is None else station.code,
        billing_mode=play.billing_mode,
        hourly_rate_rupees=rupees_text(play.hourly_rate_rupees),
        billing_increment_seconds=play.billing_increment_seconds,
        minimum_duration_seconds=play.minimum_duration_seconds,
        package_code=play.package_code,
        package_price_rupees=None if play.package_price_rupees is None else rupees_text(play.package_price_rupees),
        purchased_seconds=play.purchased_seconds,
        remaining_seconds=remaining,
        paused=play.paused_at is not None,
        pause_seconds=play.pause_seconds or 0,
        paused_at_utc=None if play.paused_at is None else play.paused_at.isoformat(),
        started_at_utc=play.started_at.isoformat(),
        started_at_local=_local(play.started_at),
        final_amount_rupees=quote.final_amount_rupees,
        amount_paid_rupees=quote.amount_paid_rupees,
        balance_rupees=quote.balance_rupees,
    )


@router.get("/{session_id}/due", response_model=DueOut)
def due(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("sessions.read")),
) -> DueOut:
    play = db.get(PlaySession, session_id)
    if play is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if play.status != SessionStatus.ACTIVE:
        raise HTTPException(status_code=409, detail="Session is already closed")
    moment = datetime.now(timezone.utc)
    return _due_amounts(db, play, moment)


def _due_amounts(db: Session, play: PlaySession, moment: datetime) -> DueOut:
    final_amount = amount_due_at(play, moment)
    paid = db.scalars(select(Payment.amount_rupees).where(Payment.session_id == play.id))
    paid_total = rupees(sum(paid, 0))
    balance = rupees(final_amount - paid_total)
    if balance < 0:
        balance = rupees(0)
    return DueOut(
        final_amount_rupees=rupees_text(final_amount),
        amount_paid_rupees=rupees_text(paid_total),
        balance_rupees=rupees_text(balance),
        as_of_local=_local(moment),
    )


@router.get("/{session_id}/receipt", response_model=ReceiptOut)
def receipt(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("sessions.read")),
) -> ReceiptOut:
    play = db.get(PlaySession, session_id)
    if play is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if play.status != SessionStatus.ENDED or play.ended_at is None or play.final_amount_rupees is None:
        raise HTTPException(status_code=409, detail="The receipt is available after the session is closed")
    station = db.get(Station, play.station_id)
    customer = db.get(Customer, play.customer_id) if play.customer_id else None
    holder = play.guest_label or ("" if customer is None else customer.display_name)
    payments = list(db.scalars(select(Payment).where(Payment.session_id == play.id).order_by(Payment.recorded_at, Payment.id)))
    paid_total = rupees(sum((payment.amount_rupees for payment in payments), 0))
    return ReceiptOut(
        id=str(play.id),
        station_code="" if station is None else station.code,
        holder_name=holder,
        billing_mode=play.billing_mode,
        hourly_rate_rupees=rupees_text(play.hourly_rate_rupees),
        package_code=play.package_code,
        started_at_local=_local(play.started_at),
        ended_at_local=_local(play.ended_at),
        final_amount_rupees=rupees_text(play.final_amount_rupees),
        amount_paid_rupees=rupees_text(paid_total),
        payments=[PaymentLine(method=payment.method, amount_rupees=rupees_text(payment.amount_rupees)) for payment in payments],
    )


@router.post("/{session_id}/extend", response_model=SessionOut)
def extend(
    session_id: uuid.UUID,
    body: ExtendIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> SessionOut:
    play = _call(
        db,
        lambda: extend_session(
            db,
            session_id=str(session_id),
            staff=staff,
            duration_seconds=body.duration_seconds,
            payment_method=body.payment_method,
        ),
    )
    return _out(db, play)


@router.post("/{session_id}/move", response_model=SessionOut)
def move(
    session_id: uuid.UUID,
    body: MoveIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> SessionOut:
    play = _call(
        db,
        lambda: move_session(
            db,
            session_id=str(session_id),
            staff=staff,
            station_code=body.station_code,
        ),
    )
    return _out(db, play)


@router.post("/{session_id}/pause", response_model=SessionOut)
def pause(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> SessionOut:
    play = _call(db, lambda: pause_session(db, session_id=str(session_id), staff=staff))
    return _out(db, play)


@router.post("/{session_id}/resume", response_model=SessionOut)
def resume(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> SessionOut:
    play = _call(db, lambda: resume_session(db, session_id=str(session_id), staff=staff))
    return _out(db, play)


@router.post("/{session_id}/lock", response_model=SessionOut)
def lock_screen(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> SessionOut:
    play = _call(db, lambda: lock_session_screen(db, session_id=str(session_id), staff=staff))
    return _out(db, play)


@router.post("/{session_id}/unlock", response_model=SessionOut)
def unlock_screen(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> SessionOut:
    play = _call(db, lambda: unlock_session_screen(db, session_id=str(session_id), staff=staff))
    return _out(db, play)


@router.post("/{session_id}/message", response_model=SessionOut)
def message(
    session_id: uuid.UUID,
    body: MessageIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> SessionOut:
    play = _call(
        db,
        lambda: set_player_message(db, session_id=str(session_id), staff=staff, text=body.text),
    )
    return _out(db, play)


@router.post("/{session_id}/player", response_model=SessionOut)
def player(
    session_id: uuid.UUID,
    body: PlayerIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> SessionOut:
    play = _call(
        db,
        lambda: set_session_player(
            db,
            session_id=str(session_id),
            staff=staff,
            customer_id=None if body.customer_id is None else str(body.customer_id),
            guest_label=body.guest_label,
        ),
    )
    return _out(db, play)


@router.post("/{session_id}/end", response_model=SessionOut)
def end(
    session_id: uuid.UUID,
    body: EndIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("sessions.operate")),
) -> SessionOut:
    play = _call(
        db,
        lambda: end_session(
            db,
            session_id=str(session_id),
            staff=staff,
            payment_method=body.payment_method,
        ),
    )
    return _out(db, play)
