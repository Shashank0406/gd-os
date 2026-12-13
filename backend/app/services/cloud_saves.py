"""Per-game save files stored under the customer id. Paths must sit on that game's allowlist."""

import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.cloud_save import CloudSave
from app.models.customer import Customer
from app.models.enums import SessionStatus
from app.models.play_app import PlayApp
from app.models.play_session import PlaySession
from app.services.agent import identify_station

MAX_BYTES = 16_000_000
MAX_ACCOUNT_BYTES = 80_000_000
LOCAL_ROOT = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\|/)")


class SaveError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def put_save(
    db: Session,
    *,
    customer: Customer,
    game_code: str,
    relative_path: str,
    content: bytes,
    now: datetime | None = None,
) -> CloudSave:
    app = _app(db, game_code)
    relative = _relative(app, relative_path)
    if len(content) > MAX_BYTES:
        raise SaveError(422, "That save file is too large")
    used = db.scalar(
        select(func.coalesce(func.sum(CloudSave.byte_size), 0)).where(CloudSave.customer_id == customer.id)
    ) or 0
    current = db.scalar(
        select(CloudSave.byte_size).where(
            CloudSave.customer_id == customer.id,
            CloudSave.game_code == app.code,
            CloudSave.relative_path == relative,
        )
    )
    if int(used) - int(current or 0) + len(content) > MAX_ACCOUNT_BYTES:
        raise SaveError(422, "This account has no room for another save file")
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    destination = _destination(customer.id, app.code, relative)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_bytes(content)
    os.replace(temporary, destination)
    row = db.scalar(
        select(CloudSave).where(
            CloudSave.customer_id == customer.id,
            CloudSave.game_code == app.code,
            CloudSave.relative_path == relative,
        )
    )
    if row is None:
        row = CloudSave(
            customer_id=customer.id,
            game_code=app.code,
            relative_path=relative,
            byte_size=len(content),
            updated_at=moment,
        )
        db.add(row)
    else:
        row.byte_size = len(content)
        row.updated_at = moment
    db.commit()
    db.refresh(row)
    return row


def list_saves(db: Session, *, customer: Customer, game_code: str) -> list[CloudSave]:
    code = game_code.strip().lower()
    return list(
        db.scalars(
            select(CloudSave)
            .where(CloudSave.customer_id == customer.id, CloudSave.game_code == code)
            .order_by(CloudSave.relative_path)
        )
    )


def read_save(db: Session, *, customer: Customer, game_code: str, relative_path: str) -> bytes:
    app = _app(db, game_code)
    relative = _relative(app, relative_path)
    row = db.scalar(
        select(CloudSave).where(
            CloudSave.customer_id == customer.id,
            CloudSave.game_code == app.code,
            CloudSave.relative_path == relative,
        )
    )
    if row is None:
        raise SaveError(404, "Save file not found")
    path = _destination(customer.id, app.code, relative)
    if not path.is_file():
        raise SaveError(404, "Save file not found")
    return path.read_bytes()


def has_save(db: Session, customer_id) -> bool:
    return db.scalar(select(CloudSave.id).where(CloudSave.customer_id == customer_id).limit(1)) is not None


def station_customer(db: Session, *, mac_address: str, hardware_uuid: str) -> Customer:
    station = identify_station(db, mac_address=mac_address, hardware_uuid=hardware_uuid)
    play = db.scalar(
        select(PlaySession).where(
            PlaySession.station_id == station.id,
            PlaySession.status == SessionStatus.ACTIVE,
        )
    )
    if play is None or play.player_logged_in_at is None or play.customer_id is None:
        raise SaveError(409, "Sign in on this PC to keep saves")
    customer = db.get(Customer, play.customer_id)
    if customer is None:
        raise SaveError(409, "Sign in on this PC to keep saves")
    return customer


def local_roots(db: Session) -> list[tuple[str, str]]:
    roots: list[tuple[str, str]] = []
    for app in db.scalars(select(PlayApp).where(PlayApp.is_active.is_(True)).order_by(PlayApp.sort_order, PlayApp.code)):
        for entry in _entries(app):
            if _is_local_root(entry):
                roots.append((app.code, entry))
    return roots


def pull_bundle(db: Session, customer: Customer) -> list[tuple[CloudSave, bytes]]:
    rows = list(
        db.scalars(
            select(CloudSave).where(CloudSave.customer_id == customer.id).order_by(CloudSave.game_code, CloudSave.relative_path)
        )
    )
    packed: list[tuple[CloudSave, bytes]] = []
    for row in rows:
        path = _destination(customer.id, row.game_code, row.relative_path)
        if path.is_file():
            packed.append((row, path.read_bytes()))
    return packed


def _app(db: Session, game_code: str) -> PlayApp:
    code = game_code.strip().lower()
    app = db.scalar(select(PlayApp).where(PlayApp.code == code, PlayApp.is_active.is_(True)))
    if app is None:
        raise SaveError(404, "Unknown game")
    if not (app.save_allowlist or "").strip():
        raise SaveError(422, "This game has no save folder")
    return app


def _entries(app: PlayApp) -> list[str]:
    return [item.strip() for item in (app.save_allowlist or "").split(";") if item.strip()]


def _is_local_root(entry: str) -> bool:
    return bool(LOCAL_ROOT.match(entry.strip()))


def _relative(app: PlayApp, relative_path: str) -> str:
    text = relative_path.strip().replace("\\", "/")
    if not text or text.startswith("/") or ":" in text:
        raise SaveError(422, "That save path is not allowed")
    parts = [part for part in text.split("/") if part]
    if any(part in {".", ".."} for part in parts):
        raise SaveError(422, "That save path is not allowed")
    relative = "/".join(parts)
    allowed = _entries(app)
    prefixes = [item.replace("\\", "/").strip("/") for item in allowed if not _is_local_root(item)]
    local_roots = [item for item in allowed if _is_local_root(item)]
    if prefixes and any(relative == prefix or relative.startswith(prefix + "/") for prefix in prefixes):
        return relative
    if local_roots and not prefixes:
        return relative
    if local_roots and prefixes:
        return relative
    raise SaveError(422, "That save path is not allowed")


def _destination(customer_id: uuid.UUID, game_code: str, relative: str) -> Path:
    root = Path(get_settings().save_root or "/tmp/gdos-saves").resolve()
    path = (root / str(customer_id) / game_code / relative).resolve()
    if root not in path.parents:
        raise SaveError(422, "That save path is not allowed")
    return path
