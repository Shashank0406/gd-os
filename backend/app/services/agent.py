"""Pair a diskless PC and tell it whether to lock. The PC does not choose."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.agent import StationAgent
from app.models.play_app import PlayApp
from app.models.customer import Customer
from app.models.enums import DeviceType, SessionStatus
from app.models.identity import User
from app.models.play_session import Payment, PlaySession
from app.models.station import Station
from app.schemas.money import rupees, rupees_text
from app.services.access import record_audit
from app.services.sessions import amount_due_at, played_seconds


class AgentError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def normalize_mac(value: str) -> str:
    raw = value.strip().lower().replace("-", "").replace(":", "")
    if len(raw) != 12 or any(character not in "0123456789abcdef" for character in raw):
        raise AgentError(422, "MAC address must be 12 hex digits")
    return ":".join(raw[index : index + 2] for index in range(0, 12, 2))


def normalize_hardware_uuid(value: str) -> str:
    try:
        return str(uuid.UUID(value.strip())).lower()
    except ValueError as exc:
        raise AgentError(422, "Hardware id must be a UUID") from exc


def pair_station(db: Session, *, station_code: str, mac_address: str, hardware_uuid: str, staff: User) -> StationAgent:
    mac = normalize_mac(mac_address)
    hardware = normalize_hardware_uuid(hardware_uuid)
    station = db.scalar(select(Station).where(Station.code == station_code))
    if station is None:
        raise AgentError(404, "Station not found")
    if station.device_type != DeviceType.PC:
        raise AgentError(422, "Only a gaming PC runs an agent")
    existing = db.get(StationAgent, station.id)
    if existing is None:
        existing = StationAgent(station_id=station.id, mac_address=mac, hardware_uuid=hardware, paired_by_user_id=staff.id)
        db.add(existing)
    else:
        existing.mac_address = mac
        existing.hardware_uuid = hardware
        existing.paired_by_user_id = staff.id
    record_audit(
        db,
        actor=staff,
        action="station.agent_paired",
        entity_type="station",
        entity_id=str(station.id),
        detail=f"station={station.code}; mac={mac}",
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AgentError(409, "That MAC address or hardware id is already paired to another station") from exc
    db.refresh(existing)
    return existing


def identify_station(db: Session, *, mac_address: str, hardware_uuid: str) -> Station:
    mac = normalize_mac(mac_address)
    hardware = normalize_hardware_uuid(hardware_uuid)
    by_mac = db.scalar(select(StationAgent).where(StationAgent.mac_address == mac))
    by_hardware = db.scalar(select(StationAgent).where(StationAgent.hardware_uuid == hardware))
    if by_mac is None and by_hardware is None:
        raise AgentError(404, "This PC is not paired")
    if by_mac is None or by_hardware is None or by_mac.station_id != by_hardware.station_id:
        raise AgentError(409, "MAC address and hardware id do not match a paired PC")
    station = db.get(Station, by_mac.station_id)
    if station is None:
        raise AgentError(404, "Station not found")
    return station


def heartbeat(
    db: Session,
    *,
    mac_address: str,
    hardware_uuid: str,
    now: datetime | None = None,
    game_running: bool | None = None,
) -> tuple[Station, str, str | None, str | None, int, str | None, str | None]:
    station = identify_station(db, mac_address=mac_address, hardware_uuid=hardware_uuid)
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    station.last_heartbeat_at = moment.astimezone(timezone.utc)
    play = _active_play(db, station)
    if play is not None and play.customer_id is not None:
        from app.services.time_ledger import start_ready_clocks

        start_ready_clocks(db, play.customer_id, moment)
    play = _expire_if_empty(db, play, moment)
    from app.services.venue_accounts import note_heartbeat

    note_heartbeat(db, station=station, game_running=game_running, now=moment)
    desired = "UNLOCK" if _unlocks_pc(play) else "LOCK"
    launch = None
    launch_seq = 0
    if play is not None and desired == "UNLOCK":
        launch = play.launched_app
        launch_seq = play.launch_seq or 0
    launch_uri = _launch_uri(db, launch) if desired == "UNLOCK" else None
    process_name = _process_name(db, launch) if desired == "UNLOCK" else None
    db.commit()
    db.refresh(station)
    return station, desired, None if play is None else str(play.id), launch, launch_seq, launch_uri, process_name


def list_play_apps(db: Session) -> list[PlayApp]:
    return list(db.scalars(select(PlayApp).where(PlayApp.is_active.is_(True)).order_by(PlayApp.sort_order, PlayApp.name)))


def _launch_uri(db: Session, code: str | None) -> str | None:
    app = _play_app(db, code)
    if app is None:
        return None
    from app.services.launch_targets import LaunchTargetError, validate_launch

    try:
        return validate_launch(app)
    except LaunchTargetError:
        return None


def _process_name(db: Session, code: str | None) -> str | None:
    app = _play_app(db, code)
    if app is None or not app.process_name:
        return None
    return app.process_name


def _play_app(db: Session, code: str | None) -> PlayApp | None:
    if not code:
        return None
    return db.scalar(select(PlayApp).where(PlayApp.code == code))


def play_view(db: Session, *, mac_address: str, hardware_uuid: str, now: datetime | None = None) -> dict:
    station = identify_station(db, mac_address=mac_address, hardware_uuid=hardware_uuid)
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    play = _active_play(db, station)
    if play is not None and play.customer_id is not None:
        from app.services.time_ledger import start_ready_clocks

        start_ready_clocks(db, play.customer_id, moment)
        db.commit()
        db.refresh(play)
    play = _expire_if_empty(db, play, moment)
    if play is None:
        return {
            "station_code": station.code,
            "desired": "LOCK",
            "holder_name": None,
            "holder_username": None,
            "billing_mode": None,
            "hourly_rate_rupees": None,
            "billing_increment_seconds": None,
            "minimum_duration_seconds": None,
            "package_code": None,
            "package_price_rupees": None,
            "purchased_seconds": None,
            "remaining_seconds": None,
            "paused": False,
            "screen_locked": False,
            "player_locked": False,
            "pause_seconds": None,
            "paused_at_utc": None,
            "started_at_utc": None,
            "player_logged_in": False,
            "clock_started": False,
            "launched_app": None,
            "player_message": None,
            "final_amount_rupees": None,
            "amount_paid_rupees": None,
            "balance_rupees": None,
            **_player_hud(db, None, station),
        }
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    from app.services.time_ledger import session_remaining_seconds

    remaining = session_remaining_seconds(db, play, moment)
    paused = play.paused_at is not None
    locked = bool(play.screen_locked)
    final_amount = amount_due_at(play, moment)
    paid = db.scalars(select(Payment.amount_rupees).where(Payment.session_id == play.id))
    paid_total = rupees(sum(paid, 0))
    balance = rupees(final_amount - paid_total)
    if balance < 0:
        balance = rupees(0)
    customer = db.get(Customer, play.customer_id) if play.customer_id else None
    holder = play.guest_label or (None if customer is None else customer.display_name)
    holder_username = None if customer is None else (customer.username or customer.email)
    return {
        "station_code": station.code,
        "desired": "UNLOCK" if _unlocks_pc(play) else "LOCK",
        "holder_name": holder,
        "holder_username": holder_username,
        "paused": paused,
        "screen_locked": locked,
        "player_locked": bool(play.player_locked),
        "player_message": play.player_message,
        "billing_mode": play.billing_mode.value,
        "hourly_rate_rupees": rupees_text(play.hourly_rate_rupees),
        "billing_increment_seconds": play.billing_increment_seconds,
        "minimum_duration_seconds": play.minimum_duration_seconds,
        "package_code": play.package_code,
        "package_price_rupees": None if play.package_price_rupees is None else rupees_text(play.package_price_rupees),
        "purchased_seconds": play.purchased_seconds,
        "remaining_seconds": remaining,
        "pause_seconds": play.pause_seconds or 0,
        "paused_at_utc": None if play.paused_at is None else play.paused_at.isoformat(),
        "started_at_utc": play.started_at.isoformat(),
        "player_logged_in": play.player_logged_in_at is not None,
        "clock_started": play.clock_started_at is not None,
        "launched_app": play.launched_app,
        "final_amount_rupees": rupees_text(final_amount),
        "amount_paid_rupees": rupees_text(paid_total),
        "balance_rupees": rupees_text(balance),
        **_player_hud(db, customer, station),
    }


def _player_hud(db: Session, customer: Customer | None, station: Station) -> dict:
    from app.services.cloud_saves import has_save
    from app.services.memberships import active_membership
    from app.services.venue_accounts import desk_note

    note = desk_note(db, station.id)
    if customer is None:
        return {
            "wallet_balance_rupees": None,
            "membership_name": None,
            "membership_ends_at_utc": None,
            "save_status": None,
            "just_play_message": note,
            "recent_codes": [],
        }
    membership = active_membership(db, customer.id)
    return {
        "wallet_balance_rupees": rupees_text(customer.wallet_balance_rupees),
        "membership_name": None if membership is None else membership.plan_name,
        "membership_ends_at_utc": None if membership is None else membership.ends_at.isoformat(),
        "save_status": "saved" if has_save(db, customer.id) else "none",
        "just_play_message": note,
        "recent_codes": _recent_codes(db, customer.id),
    }


def _recent_codes(db: Session, customer_id) -> list[str]:
    from app.services.sessions import recent_codes

    return recent_codes(db, customer_id)


def _expire_if_empty(db: Session, play: PlaySession | None, moment: datetime) -> PlaySession | None:
    if play is None or play.clock_started_at is None:
        return play
    from app.services.sessions import end_session
    from app.services.time_ledger import session_remaining_seconds

    if session_remaining_seconds(db, play, moment) > 0:
        return play
    end_session(db, session_id=str(play.id), staff=None, now=moment)
    return None


def _unlocks_pc(play: PlaySession | None) -> bool:
    return (
        play is not None
        and play.paused_at is None
        and not play.screen_locked
        and not play.player_locked
        and play.clock_started_at is not None
    )


def _active_play(db: Session, station: Station) -> PlaySession | None:
    return db.scalar(
        select(PlaySession).where(
            PlaySession.station_id == station.id,
            PlaySession.status == SessionStatus.ACTIVE,
        )
    )


def desired_for_stations(db: Session, stations: list[Station]) -> dict[uuid.UUID, str | None]:
    pc_ids = [station.id for station in stations if station.device_type == DeviceType.PC]
    if not pc_ids:
        return {station.id: None for station in stations}
    paired = set(db.scalars(select(StationAgent.station_id).where(StationAgent.station_id.in_(pc_ids))))
    plays = list(
        db.scalars(
            select(PlaySession).where(
                PlaySession.station_id.in_(pc_ids),
                PlaySession.status == SessionStatus.ACTIVE,
            )
        )
    )
    unlocked = {play.station_id for play in plays if _unlocks_pc(play)}
    result: dict[uuid.UUID, str | None] = {}
    for station in stations:
        if station.device_type != DeviceType.PC:
            result[station.id] = None
        elif station.id not in paired:
            result[station.id] = "UNPAIRED"
        elif station.id in unlocked:
            result[station.id] = "UNLOCK"
        else:
            result[station.id] = "LOCK"
    return result
