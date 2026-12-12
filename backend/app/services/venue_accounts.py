"""Venue launcher accounts. Ciphertext stays on the server. The PC is told to ask the desk."""

import base64
import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.identity import User
from app.models.play_session import PlaySession
from app.models.station import Station
from app.models.venue import VenueAccount, VenueCheckout
from app.services.access import record_audit

DESK_NOTE = "Ask the desk. A venue account is reserved for this PC."


class VenueError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def store_account(db: Session, *, actor: User, launcher: str, label: str, secret: str) -> VenueAccount:
    launcher_name = _launcher(launcher)
    shown = " ".join(label.split())
    if not shown or len(shown) > 80:
        raise VenueError(422, "Label is required")
    if not secret or len(secret) > 200:
        raise VenueError(422, "Secret is required")
    row = VenueAccount(
        launcher=launcher_name,
        label=shown,
        secret_ciphertext=_encrypt(secret),
        status="available",
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError as exc:
        raise VenueError(409, "That venue account label is already used") from exc
    record_audit(
        db,
        actor=actor,
        action="venue_account.stored",
        entity_type="venue_account",
        entity_id=str(row.id),
        detail=f"launcher={launcher_name}; label={shown}",
    )
    db.commit()
    db.refresh(row)
    return row


def list_accounts(db: Session) -> list[dict]:
    rows = list(db.scalars(select(VenueAccount).order_by(VenueAccount.launcher, VenueAccount.label)))
    open_rows = list(db.scalars(select(VenueCheckout).where(VenueCheckout.released_at.is_(None))))
    held = {item.account_id: item for item in open_rows}
    result = []
    for row in rows:
        checkout = held.get(row.id)
        station = None if checkout is None else db.get(Station, checkout.station_id)
        result.append(
            {
                "id": str(row.id),
                "launcher": row.launcher,
                "label": row.label,
                "status": "out" if checkout is not None else row.status,
                "station_code": None if station is None else station.code,
                "game_code": None if checkout is None else checkout.game_code,
            }
        )
    return result


def checkout_for_launch(
    db: Session,
    *,
    play: PlaySession,
    launcher: str,
    game_code: str,
    now: datetime | None = None,
) -> VenueCheckout:
    moment = _utc(now)
    existing = _open_for_station(db, play.station_id)
    if existing is not None and existing.game_code == game_code:
        existing.last_seen_at = moment
        return existing
    account = db.scalar(
        select(VenueAccount)
        .where(VenueAccount.launcher == _launcher(launcher), VenueAccount.status == "available")
        .order_by(VenueAccount.label)
    )
    if account is None:
        raise VenueError(409, "No venue account is free. Ask the desk.")
    if existing is not None:
        _release(db, existing, moment, reason="replaced")
    row = VenueCheckout(
        account_id=account.id,
        station_id=play.station_id,
        session_id=play.id,
        game_code=game_code,
        checked_out_at=moment,
        last_seen_at=moment,
        game_running=False,
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError as exc:
        raise VenueError(409, "That venue account is already out") from exc
    record_audit(
        db,
        actor=None,
        action="venue_checkout.opened",
        entity_type="venue_checkout",
        entity_id=str(row.id),
        detail=f"game={game_code}; launcher={account.launcher}",
    )
    return row


def note_heartbeat(
    db: Session,
    *,
    station: Station,
    game_running: bool | None,
    now: datetime | None = None,
) -> None:
    moment = _utc(now)
    timeout = timedelta(seconds=get_settings().checkout_timeout_seconds)
    open_rows = list(db.scalars(select(VenueCheckout).where(VenueCheckout.released_at.is_(None))))
    for row in open_rows:
        if row.station_id == station.id:
            if game_running is False:
                _release(db, row, moment, reason="process-gone")
                continue
            row.last_seen_at = moment
            if game_running is True:
                row.game_running = True
            continue
        if row.last_seen_at < moment - timeout:
            _release(db, row, moment, reason="heartbeat-timeout")
    db.commit()


def release_checkout(db: Session, checkout_id: uuid.UUID, *, now: datetime | None = None) -> VenueCheckout:
    row = db.get(VenueCheckout, checkout_id)
    if row is None:
        raise VenueError(404, "Checkout not found")
    if row.released_at is not None:
        return row
    _release(db, row, _utc(now), reason="staff")
    db.commit()
    db.refresh(row)
    return row


def desk_note(db: Session, station_id) -> str | None:
    row = _open_for_station(db, station_id)
    if row is None:
        return None
    return DESK_NOTE


def _open_for_station(db: Session, station_id) -> VenueCheckout | None:
    return db.scalar(
        select(VenueCheckout).where(
            VenueCheckout.station_id == station_id,
            VenueCheckout.released_at.is_(None),
        )
    )


def _release(db: Session, row: VenueCheckout, moment: datetime, *, reason: str) -> None:
    if row.released_at is not None:
        return
    row.released_at = moment
    row.game_running = False
    record_audit(
        db,
        actor=None,
        action="venue_checkout.released",
        entity_type="venue_checkout",
        entity_id=str(row.id),
        detail=f"reason={reason}; game={row.game_code}",
    )


def _encrypt(secret: str) -> str:
    key = get_settings().venue_secret_key.strip()
    if not key or key == "change-me":
        raise VenueError(422, "Set VENUE_SECRET_KEY before storing a venue account")
    token = Fernet(_fernet_key(key)).encrypt(secret.encode("utf-8"))
    return token.decode("ascii")


def _fernet_key(secret: str) -> bytes:
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _launcher(value: str) -> str:
    name = value.strip().lower()
    if name not in {"steam", "epic", "riot", "battlenet", "ea", "discord"}:
        raise VenueError(422, "Launcher must be steam, epic, riot, battlenet, ea, or discord")
    return name


def _utc(now: datetime | None) -> datetime:
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _decrypt_for_tests(ciphertext: str) -> str:
    """Tests prove a secret can be unlocked only with the server key. Player APIs do not call this."""
    key = get_settings().venue_secret_key.strip()
    try:
        return Fernet(_fernet_key(key)).decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise VenueError(422, "Venue secret could not be read") from exc
