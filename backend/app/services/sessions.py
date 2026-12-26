"""Start, extend, and end sessions. Money is copied from the price tables at start."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.enums import BillingMode, DeviceType, PaymentMethod, ReservationStatus, SessionStatus, StationStatus
from app.models.identity import User
from app.models.play_session import Payment, PlaySession, SessionExtension, SessionStay
from app.models.reservation import Reservation
from app.models.pricing import Package, PricingPlan
from app.models.station import Station
from app.schemas.money import rupees, rupees_text
from app.services.access import record_audit
from app.services.memberships import active_membership, member_hourly_rate
from app.services.pricing import PricingError, hourly_rate_at
from app.services.wallet import CASH_IN, WalletError, spend as spend_wallet
from app.services.billing import (
    charge_rupees,
    extension_seconds,
    overtime_seconds,
    postpaid_billable_seconds,
    prepaid_purchase_seconds,
)

ZERO = Decimal("0.00")


class SessionError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def start_session(
    db: Session,
    *,
    station_code: str,
    staff: User | None,
    billing_mode: BillingMode,
    customer_id: str | None = None,
    guest_label: str | None = None,
    package_code: str | None = None,
    duration_seconds: int | None = None,
    payment_method: PaymentMethod | None = None,
    reservation_id: str | None = None,
    now: datetime | None = None,
    player_logged_in: bool = False,
) -> PlaySession:
    from app.services.reservations import ReservationError, claim_for_start, mark_started
    from app.services.time_ledger import remaining_seconds

    started_at = _utc(now)
    station = _available_station(db, station_code)
    if billing_mode == BillingMode.POSTPAID:
        raise SessionError(422, "Pay upfront. Postpaid play is not used")
    if guest_label:
        raise SessionError(422, "Play needs a GD account")
    customer = _customer(db, customer_id) if customer_id else None
    if customer is None:
        raise SessionError(422, "Choose a GD account")
    try:
        reservation = claim_for_start(
            db,
            station=station,
            reservation_id=reservation_id,
            started_at=started_at,
            customer_id=str(customer.id),
        )
    except ReservationError as exc:
        raise SessionError(exc.status_code, exc.detail) from exc
    if billing_mode == BillingMode.ACCOUNT_TIME and station.device_type != DeviceType.PC:
        raise SessionError(422, "Account time is for PCs")
    if station.device_type == DeviceType.PC and billing_mode not in {BillingMode.ACCOUNT_TIME, BillingMode.FREE_PLAY}:
        billing_mode = BillingMode.ACCOUNT_TIME
    plan = _plan_for(db, station)
    try:
        hourly_rate, schedule_label = hourly_rate_at(db, plan, started_at)
    except PricingError as exc:
        raise SessionError(exc.status_code, exc.detail) from exc
    membership = active_membership(db, customer.id, started_at)
    if membership is not None and station.device_type != DeviceType.PC:
        member_rate = member_hourly_rate(membership, station.device_type)
        if member_rate is not None:
            hourly_rate = rupees(member_rate)
            schedule_label = membership.plan_name or "Member"
    package = _package_for(db, station, package_code, started_at) if package_code else None
    if station.device_type in {DeviceType.PS5, DeviceType.RACING_SIMULATOR} and billing_mode != BillingMode.FREE_PLAY:
        if package is None:
            raise SessionError(422, "Choose a package")
        billing_mode = BillingMode.PREPAID
    if billing_mode == BillingMode.ACCOUNT_TIME:
        purchased = remaining_seconds(db, customer.id, started_at)
        due_now = ZERO
    else:
        purchased, due_now = _opening_quote(billing_mode, plan, package, duration_seconds, hourly_rate)
    if due_now > 0 and payment_method not in CASH_IN:
        raise SessionError(422, "Choose cash, UPI, or card for the amount due now")

    claimed = db.execute(
        update(Station)
        .where(Station.id == station.id, Station.status == StationStatus.AVAILABLE)
        .values(status=StationStatus.IN_SESSION)
    )
    if claimed.rowcount != 1:
        raise SessionError(409, "Station is not available")

    snapshot = {
        "hourly_rate_rupees": rupees_text(hourly_rate),
        "schedule_label": schedule_label,
        "billing_increment_seconds": plan.billing_increment_seconds,
        "minimum_duration_seconds": plan.minimum_duration_seconds,
        "package_code": None if package is None else package.code,
        "package_price_rupees": None if package is None else rupees_text(package.price_rupees),
        "purchased_seconds": purchased,
        "billing_mode": billing_mode.value,
    }
    clock_start = None
    logged_in = None
    if billing_mode == BillingMode.PREPAID or billing_mode == BillingMode.FREE_PLAY:
        clock_start = started_at
        logged_in = started_at
    elif player_logged_in:
        logged_in = started_at
        if purchased > 0:
            clock_start = started_at
    play = PlaySession(
        station_id=station.id,
        customer_id=customer.id,
        guest_label=None,
        staff_user_id=None if staff is None else staff.id,
        player_logged_in_at=logged_in,
        clock_started_at=clock_start,
        status=SessionStatus.ACTIVE,
        billing_mode=billing_mode,
        started_at=started_at,
        scheduled_end_at=None if purchased == 0 or clock_start is None else clock_start + timedelta(seconds=purchased),
        hourly_rate_rupees=hourly_rate,
        billing_increment_seconds=plan.billing_increment_seconds,
        minimum_duration_seconds=plan.minimum_duration_seconds,
        purchased_seconds=purchased,
        package_code=None if package is None else package.code,
        package_price_rupees=None if package is None else rupees(package.price_rupees),
        pricing_snapshot=snapshot,
    )
    db.add(play)
    try:
        db.flush()
        if reservation is not None:
            mark_started(reservation, play.id)
        if due_now > 0 and payment_method is not None:
            _take_payment(db, play, due_now, payment_method, staff, started_at)
        elif billing_mode == BillingMode.FREE_PLAY:
            _record_payment(db, play, ZERO, PaymentMethod.FREE, staff, started_at)
        _open_stay(db, play, station.id, started_at)
        record_audit(
            db,
            actor=staff,
            action="session.started",
            entity_type="session",
            entity_id=str(play.id),
            detail=f"station={station.code}; mode={billing_mode.value}; due={rupees_text(due_now)}",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SessionError(409, "That station or customer already has an active session") from exc
    db.refresh(play)
    return play


def player_login(
    db: Session,
    *,
    customer: Customer,
    station: Station,
    now: datetime | None = None,
) -> PlaySession:
    moment = _utc(now)
    play = db.scalar(
        select(PlaySession).where(PlaySession.station_id == station.id, PlaySession.status == SessionStatus.ACTIVE)
    )
    if play is None:
        held = db.scalar(
            select(PlaySession).where(
                PlaySession.customer_id == customer.id,
                PlaySession.status == SessionStatus.ACTIVE,
            )
        )
        if held is not None:
            other = db.get(Station, held.station_id)
            where = other.code if other is not None else "another PC"
            raise SessionError(409, f"This account is already on {where}")
        return start_session(
            db,
            station_code=station.code,
            staff=None,
            billing_mode=BillingMode.ACCOUNT_TIME,
            customer_id=str(customer.id),
            now=moment,
            player_logged_in=True,
        )
    if play.customer_id != customer.id:
        raise SessionError(409, "This PC is held for another account")
    if play.player_locked:
        raise SessionError(409, "This PC is locked. Enter the password to continue")
    play.player_logged_in_at = play.player_logged_in_at or moment
    from app.services.time_ledger import remaining_seconds

    bank = remaining_seconds(db, customer.id, moment)
    if bank > 0 and play.clock_started_at is None:
        play.clock_started_at = moment
        play.purchased_seconds = bank
        play.scheduled_end_at = moment + timedelta(seconds=bank)
    db.commit()
    db.refresh(play)
    return play


def player_logout(
    db: Session,
    *,
    customer: Customer,
    station: Station,
    now: datetime | None = None,
) -> PlaySession | None:
    play = db.scalar(
        select(PlaySession).where(PlaySession.station_id == station.id, PlaySession.status == SessionStatus.ACTIVE)
    )
    if play is None:
        return None
    if play.customer_id != customer.id:
        raise SessionError(409, "This PC is held for another account")
    if play.player_locked:
        raise SessionError(409, "This PC is locked. Enter the password to continue")
    return end_session(db, session_id=str(play.id), staff=None, now=now)


def launch_app(db: Session, play: PlaySession, app_code: str) -> PlaySession:
    from app.models.play_app import PlayApp

    code = app_code.strip().lower()
    app = db.scalar(select(PlayApp).where(PlayApp.code == code, PlayApp.is_active.is_(True)))
    if app is None:
        raise SessionError(422, "Unknown app")
    if play.player_locked:
        raise SessionError(409, "This PC is locked. Enter the password to continue")
    if play.clock_started_at is None:
        raise SessionError(409, "Recharge the GD account to play")
    from app.services.launch_targets import LaunchTargetError, validate_launch

    try:
        validate_launch(app)
    except LaunchTargetError as exc:
        raise SessionError(exc.status_code, exc.detail) from exc
    if (app.account_mode or "own") == "just_play":
        from app.services.venue_accounts import VenueError, checkout_for_launch

        try:
            checkout_for_launch(db, play=play, launcher=_launcher_for(app), game_code=code)
        except VenueError as exc:
            raise SessionError(exc.status_code, exc.detail) from exc
    play.launched_app = code
    play.launch_seq = (play.launch_seq or 0) + 1
    if play.customer_id is not None:
        _remember_launch(db, play.customer_id, code)
    record_audit(
        db,
        actor=None,
        action="play.launch",
        entity_type="play_session",
        entity_id=str(play.id),
        detail=f"code={code}; kind={app.launch_kind}; mode={app.account_mode}",
    )
    db.commit()
    db.refresh(play)
    return play


def recent_codes(db: Session, customer_id, limit: int = 6) -> list[str]:
    from app.models.play_recent import PlayRecent

    if customer_id is None:
        return []
    return list(
        db.scalars(
            select(PlayRecent.game_code)
            .where(PlayRecent.customer_id == customer_id)
            .order_by(PlayRecent.used_at.desc())
            .limit(limit)
        )
    )


def _remember_launch(db: Session, customer_id, code: str) -> None:
    from app.models.play_recent import PlayRecent

    from sqlalchemy import func

    moment = datetime.now(timezone.utc)
    latest = db.scalar(select(func.max(PlayRecent.used_at)).where(PlayRecent.customer_id == customer_id))
    if latest is not None and moment <= latest:
        moment = latest + timedelta(microseconds=1)
    row = db.scalar(
        select(PlayRecent).where(PlayRecent.customer_id == customer_id, PlayRecent.game_code == code)
    )
    if row is None:
        db.add(PlayRecent(customer_id=customer_id, game_code=code, used_at=moment))
        return
    row.used_at = moment


def _launcher_for(app) -> str:
    code = (app.code or "").lower()
    if code in {"steam", "epic", "riot", "discord", "battlenet", "ea"}:
        return code
    publisher = (app.publisher or "").lower()
    for name in ("steam", "epic", "riot", "discord", "battlenet", "ea"):
        if name in publisher or name in code:
            return "epic" if name == "epic" else name
    return "steam"


def extend_session(
    db: Session,
    *,
    session_id: str,
    staff: User,
    duration_seconds: int,
    payment_method: PaymentMethod | None = None,
    now: datetime | None = None,
) -> PlaySession:
    moment = _utc(now)
    play = _active(db, session_id)
    if play.billing_mode == BillingMode.ACCOUNT_TIME:
        raise SessionError(422, "Recharge this GD account. PC time is not added on the session")
    added = extension_seconds(duration_seconds, play.billing_increment_seconds)
    amount = ZERO if play.billing_mode == BillingMode.POSTPAID or play.billing_mode == BillingMode.FREE_PLAY else charge_rupees(play.hourly_rate_rupees, added)
    if amount > 0 and payment_method not in CASH_IN and payment_method != PaymentMethod.WALLET:
        raise SessionError(422, "Choose cash, UPI, card, or wallet for the extension")
    if play.billing_mode == BillingMode.PREPAID:
        play.purchased_seconds += added
        base = play.started_at
        play.scheduled_end_at = base + timedelta(seconds=play.purchased_seconds)
    else:
        anchor = play.scheduled_end_at or moment
        play.scheduled_end_at = anchor + timedelta(seconds=added)
    db.add(
        SessionExtension(
            session_id=play.id,
            added_seconds=added,
            amount_rupees=amount,
            staff_user_id=staff.id,
            created_at=moment,
        )
    )
    if amount > 0 and payment_method is not None:
        _take_payment(db, play, amount, payment_method, staff, moment)
    record_audit(
        db,
        actor=staff,
        action="session.extended",
        entity_type="session",
        entity_id=str(play.id),
        detail=f"added_seconds={added}; amount={rupees_text(amount)}",
    )
    db.commit()
    db.refresh(play)
    return play


def move_session(
    db: Session,
    *,
    session_id: str,
    staff: User,
    station_code: str,
    now: datetime | None = None,
) -> PlaySession:
    moment = _utc(now)
    play = _active(db, session_id)
    source = db.get(Station, play.station_id)
    if source is None:
        raise SessionError(404, "Station not found")
    if source.code == station_code:
        raise SessionError(422, "The session is already on that station")
    target = _available_station(db, station_code)
    if target.device_type != source.device_type:
        raise SessionError(422, "Move only to the same kind of station")
    covering = db.scalar(
        select(Reservation).where(
            Reservation.station_id == target.id,
            Reservation.status == ReservationStatus.SCHEDULED,
            Reservation.starts_at <= moment,
            Reservation.ends_at > moment,
        )
    )
    if covering is not None:
        raise SessionError(409, "This station is reserved")
    claimed = db.execute(
        update(Station)
        .where(Station.id == target.id, Station.status == StationStatus.AVAILABLE)
        .values(status=StationStatus.IN_SESSION)
    )
    if claimed.rowcount != 1:
        raise SessionError(409, "Station is not available")
    db.execute(
        update(Station)
        .where(Station.id == source.id, Station.status == StationStatus.IN_SESSION)
        .values(status=StationStatus.AVAILABLE)
    )
    _close_stay(db, play, moment)
    play.station_id = target.id
    _open_stay(db, play, target.id, moment)
    record_audit(
        db,
        actor=staff,
        action="session.moved",
        entity_type="session",
        entity_id=str(play.id),
        detail=f"from={source.code}; to={target.code}",
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SessionError(409, "That station or customer already has an active session") from exc
    db.refresh(play)
    return play


def pause_session(
    db: Session,
    *,
    session_id: str,
    staff: User,
    now: datetime | None = None,
) -> PlaySession:
    moment = _utc(now)
    play = _active(db, session_id)
    if play.paused_at is not None:
        raise SessionError(409, "The session is already paused")
    play.paused_at = moment
    record_audit(
        db,
        actor=staff,
        action="session.paused",
        entity_type="session",
        entity_id=str(play.id),
        detail="paused",
    )
    db.commit()
    db.refresh(play)
    return play


def resume_session(
    db: Session,
    *,
    session_id: str,
    staff: User,
    now: datetime | None = None,
) -> PlaySession:
    moment = _utc(now)
    play = _active(db, session_id)
    if play.paused_at is None:
        raise SessionError(409, "The session is not paused")
    _fold_pause(play, moment)
    record_audit(
        db,
        actor=staff,
        action="session.resumed",
        entity_type="session",
        entity_id=str(play.id),
        detail=f"pause_seconds={play.pause_seconds}",
    )
    db.commit()
    db.refresh(play)
    return play


def lock_session_screen(db: Session, *, session_id: str, staff: User) -> PlaySession:
    play = _active(db, session_id)
    station = db.get(Station, play.station_id)
    if station is None or station.device_type != DeviceType.PC:
        raise SessionError(422, "Only a gaming PC can be locked from the floor")
    if play.screen_locked:
        raise SessionError(409, "The PC is already locked")
    play.screen_locked = True
    record_audit(
        db,
        actor=staff,
        action="session.screen_locked",
        entity_type="session",
        entity_id=str(play.id),
        detail=station.code,
    )
    db.commit()
    db.refresh(play)
    return play


def player_lock_session(
    db: Session,
    *,
    customer: Customer,
    station: Station,
) -> PlaySession:
    play = db.scalar(
        select(PlaySession).where(PlaySession.station_id == station.id, PlaySession.status == SessionStatus.ACTIVE)
    )
    if play is None or play.player_logged_in_at is None:
        raise SessionError(409, "Sign in before locking this PC")
    if play.customer_id != customer.id:
        raise SessionError(409, "This PC is held for another account")
    if play.player_locked:
        raise SessionError(409, "This PC is already locked")
    play.player_locked = True
    record_audit(
        db,
        actor=None,
        action="session.player_locked",
        entity_type="session",
        entity_id=str(play.id),
        detail=station.code,
    )
    db.commit()
    db.refresh(play)
    return play


def player_unlock_session(
    db: Session,
    *,
    customer: Customer,
    station: Station,
) -> PlaySession:
    play = db.scalar(
        select(PlaySession).where(PlaySession.station_id == station.id, PlaySession.status == SessionStatus.ACTIVE)
    )
    if play is None or not play.player_locked:
        raise SessionError(409, "This PC is not locked")
    if play.customer_id != customer.id:
        raise SessionError(409, "This PC is held for another account")
    play.player_locked = False
    record_audit(
        db,
        actor=None,
        action="session.player_unlocked",
        entity_type="session",
        entity_id=str(play.id),
        detail=station.code,
    )
    db.commit()
    db.refresh(play)
    return play


def unlock_session_screen(db: Session, *, session_id: str, staff: User) -> PlaySession:
    play = _active(db, session_id)
    if not play.screen_locked and not play.player_locked:
        raise SessionError(409, "The PC is not locked")
    play.screen_locked = False
    play.player_locked = False
    station = db.get(Station, play.station_id)
    record_audit(
        db,
        actor=staff,
        action="session.screen_unlocked",
        entity_type="session",
        entity_id=str(play.id),
        detail="" if station is None else station.code,
    )
    db.commit()
    db.refresh(play)
    return play


def set_player_message(
    db: Session,
    *,
    session_id: str,
    staff: User,
    text: str | None,
    now: datetime | None = None,
) -> PlaySession:
    moment = _utc(now)
    play = _active(db, session_id)
    note = (text or "").strip()
    if len(note) > 200:
        raise SessionError(422, "Keep the note under 200 characters")
    play.player_message = note or None
    play.player_message_at = None if not note else moment
    record_audit(
        db,
        actor=staff,
        action="session.message_cleared" if not note else "session.message_sent",
        entity_type="session",
        entity_id=str(play.id),
        detail="cleared" if not note else note,
    )
    db.commit()
    db.refresh(play)
    return play


def set_session_player(
    db: Session,
    *,
    session_id: str,
    staff: User,
    customer_id: str | None = None,
    guest_label: str | None = None,
) -> PlaySession:
    play = _active(db, session_id)
    label = guest_label.strip() if guest_label else None
    has_customer = bool(customer_id)
    has_guest = bool(label)
    if has_guest:
        raise SessionError(422, "Play needs a GD account")
    if not has_customer:
        raise SessionError(422, "Choose a GD account")
    customer = _customer(db, customer_id)
    play.customer_id = customer.id
    play.guest_label = None
    detail = f"customer={customer.username}"
    record_audit(
        db,
        actor=staff,
        action="session.player_changed",
        entity_type="session",
        entity_id=str(play.id),
        detail=detail,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SessionError(409, "That customer already has an active session") from exc
    db.refresh(play)
    return play


def end_session(
    db: Session,
    *,
    session_id: str,
    staff: User | None,
    payment_method: PaymentMethod | None = None,
    now: datetime | None = None,
) -> PlaySession:
    ended_at = _utc(now)
    play = _active(db, session_id)
    if ended_at < play.started_at:
        raise SessionError(422, "End time is before the session start")
    _fold_pause(play, ended_at)
    if play.billing_mode == BillingMode.ACCOUNT_TIME and play.customer_id is not None:
        from app.services.time_ledger import deduct_played

        deduct_played(db, play.customer_id, played_seconds(play, ended_at), ended_at)
    final_amount = amount_due_at(play, ended_at)
    paid = _paid(db, play.id)
    balance = rupees(final_amount - paid)
    if balance < 0:
        balance = ZERO
    if balance > 0 and (staff is None or payment_method not in CASH_IN):
        raise SessionError(422, "Choose cash, UPI, or card for the remaining amount")
    play.status = SessionStatus.ENDED
    play.ended_at = ended_at
    play.final_amount_rupees = final_amount
    _close_stay(db, play, ended_at)
    if balance > 0 and payment_method is not None:
        _take_payment(db, play, balance, payment_method, staff, ended_at)
    db.execute(
        update(Station)
        .where(Station.id == play.station_id, Station.status == StationStatus.IN_SESSION)
        .values(status=StationStatus.AVAILABLE)
    )
    record_audit(
        db,
        actor=staff,
        action="session.ended",
        entity_type="session",
        entity_id=str(play.id),
        detail=f"final={rupees_text(final_amount)}; balance={rupees_text(balance)}",
    )
    db.commit()
    db.refresh(play)
    return play


def played_seconds(play: PlaySession, moment: datetime) -> int:
    now = _utc(moment)
    started = play.clock_started_at
    if started is None:
        return 0
    wall = max(0, int((now - _aware(started)).total_seconds()))
    paused = play.pause_seconds or 0
    if play.paused_at is not None:
        paused += max(0, int((now - _aware(play.paused_at)).total_seconds()))
    return max(0, wall - paused)


def amount_due_at(play: PlaySession, ended_at: datetime) -> Decimal:
    if play.billing_mode in {BillingMode.FREE_PLAY, BillingMode.ACCOUNT_TIME}:
        return ZERO
    if play.package_price_rupees is not None:
        return rupees(play.package_price_rupees)
    elapsed = played_seconds(play, ended_at)
    if play.billing_mode == BillingMode.POSTPAID:
        seconds = postpaid_billable_seconds(elapsed, play.billing_increment_seconds, play.minimum_duration_seconds)
        return charge_rupees(play.hourly_rate_rupees, seconds)
    return charge_rupees(play.hourly_rate_rupees, play.purchased_seconds)


def _opening_quote(
    mode: BillingMode,
    plan: PricingPlan,
    package: Package | None,
    duration_seconds: int | None,
    hourly_rate: Decimal,
) -> tuple[int, Decimal]:
    if mode == BillingMode.FREE_PLAY:
        if package is not None:
            raise SessionError(422, "Free play does not use a package")
        return 0, ZERO
    if package is not None and mode == BillingMode.PREPAID:
        return package.duration_seconds, rupees(package.price_rupees)
    if package is not None and mode == BillingMode.POSTPAID:
        return package.duration_seconds, ZERO
    if mode == BillingMode.PREPAID:
        if duration_seconds is None:
            raise SessionError(422, "Prepaid hourly play needs a duration")
        purchased = prepaid_purchase_seconds(duration_seconds, plan.billing_increment_seconds, plan.minimum_duration_seconds)
        return purchased, charge_rupees(hourly_rate, purchased)
    return 0, ZERO


def _available_station(db: Session, code: str) -> Station:
    station = db.scalar(select(Station).where(Station.code == code))
    if station is None:
        raise SessionError(404, "Station not found")
    if not station.is_customer_station or not station.is_billable:
        raise SessionError(422, "This station cannot be billed")
    if station.status != StationStatus.AVAILABLE:
        raise SessionError(409, "Station is not available")
    return station


def _plan_for(db: Session, station: Station) -> PricingPlan:
    override = db.scalar(
        select(PricingPlan).where(PricingPlan.station_id == station.id, PricingPlan.is_active.is_(True))
    )
    if override is not None:
        return override
    plan = db.scalar(
        select(PricingPlan).where(
            PricingPlan.device_type == station.device_type,
            PricingPlan.station_id.is_(None),
            PricingPlan.is_active.is_(True),
        )
    )
    if plan is None:
        raise SessionError(422, "No price is configured for this station")
    return plan


def _package_for(db: Session, station: Station, code: str, now: datetime) -> Package:
    package = db.scalar(select(Package).where(Package.code == code, Package.is_active.is_(True)))
    if package is None:
        raise SessionError(404, "Package not found")
    if package.device_type != station.device_type:
        raise SessionError(422, "That package is for a different device")
    return _sim_happy_hour(db, package, now)


def _sim_happy_hour(db: Session, package: Package, now: datetime) -> Package:
    if package.code not in {"SIM-30", "SIM-30-HH"}:
        return package
    from app.services.time_ledger import happy_hour_open

    wanted = "SIM-30-HH" if happy_hour_open(db, now) else "SIM-30"
    if package.code == wanted:
        return package
    alt = db.scalar(select(Package).where(Package.code == wanted, Package.is_active.is_(True)))
    return package if alt is None else alt


def _customer(db: Session, customer_id: str) -> Customer:
    from app.services.customers import can_sign_in

    customer = db.get(Customer, customer_id)
    if customer is None or not customer.is_active:
        raise SessionError(404, "Customer not found")
    if not can_sign_in(customer):
        raise SessionError(422, "This account cannot sign in. Create a GD account.")
    return customer


def _open_stay(db: Session, play: PlaySession, station_id, started_at: datetime) -> None:
    db.add(
        SessionStay(
            session_id=play.id,
            station_id=station_id,
            started_at=started_at,
        )
    )


def _close_stay(db: Session, play: PlaySession, ended_at: datetime) -> None:
    stay = db.scalar(
        select(SessionStay).where(SessionStay.session_id == play.id, SessionStay.ended_at.is_(None))
    )
    if stay is None:
        db.add(
            SessionStay(
                session_id=play.id,
                station_id=play.station_id,
                started_at=play.started_at,
                ended_at=ended_at,
            )
        )
        return
    stay.ended_at = ended_at


def _active(db: Session, session_id: str) -> PlaySession:
    play = db.get(PlaySession, session_id)
    if play is None:
        raise SessionError(404, "Session not found")
    if play.status != SessionStatus.ACTIVE:
        raise SessionError(409, "Session is already closed")
    return play


def _paid(db: Session, session_id) -> Decimal:
    amounts = db.scalars(select(Payment.amount_rupees).where(Payment.session_id == session_id))
    return rupees(sum(amounts, ZERO))


def _take_payment(db: Session, play: PlaySession, amount: Decimal, method: PaymentMethod, staff: User, moment: datetime) -> None:
    if method == PaymentMethod.WALLET:
        try:
            spend_wallet(
                db,
                customer_id=play.customer_id,
                staff=staff,
                amount_rupees=amount,
                session_id=play.id,
                now=moment,
            )
        except WalletError as exc:
            raise SessionError(exc.status_code, exc.detail) from exc
    _record_payment(db, play, amount, method, staff, moment)


def _record_payment(db: Session, play: PlaySession, amount: Decimal, method: PaymentMethod, staff: User, moment: datetime) -> None:
    db.add(
        Payment(
            session_id=play.id,
            amount_rupees=rupees(amount),
            method=method,
            staff_user_id=staff.id,
            recorded_at=moment,
        )
    )


def _fold_pause(play: PlaySession, moment: datetime) -> None:
    if play.paused_at is None:
        return
    extra = max(0, int((_utc(moment) - _aware(play.paused_at)).total_seconds()))
    play.pause_seconds = (play.pause_seconds or 0) + extra
    play.paused_at = None


def _aware(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _utc(moment: datetime | None) -> datetime:
    current = moment or datetime.now(timezone.utc)
    if current.tzinfo is None:
        return current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)
