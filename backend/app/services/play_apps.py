import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.identity import User
from app.models.play_app import PlayApp
from app.services.access import record_audit

CODE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,30}$")


class PlayAppError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail


def list_all(db: Session) -> list[PlayApp]:
    return list(db.scalars(select(PlayApp).order_by(PlayApp.sort_order, PlayApp.name)))


def create_app(
    db: Session,
    *,
    actor: User,
    code: str,
    name: str,
    group_name: str,
    blurb: str,
    launch_uri: str,
    sort_order: int = 50,
) -> PlayApp:
    code = _code(code)
    group_name = _group(group_name)
    name = _text(name, "Name")
    blurb = _text(blurb, "Blurb", 80)
    launch_uri = _text(launch_uri, "Launch URI", 200)
    if db.scalar(select(PlayApp.id).where(PlayApp.code == code)) is not None:
        raise PlayAppError(409, "That app code is already used")
    app = PlayApp(
        code=code,
        name=name,
        group_name=group_name,
        blurb=blurb,
        launch_uri=launch_uri,
        sort_order=sort_order,
        is_active=True,
    )
    db.add(app)
    db.flush()
    record_audit(
        db,
        actor=actor,
        action="play_app.created",
        entity_type="play_app",
        entity_id=str(app.id),
        detail=f"code={code}; group={group_name}",
    )
    db.commit()
    db.refresh(app)
    return app


def update_app(
    db: Session,
    *,
    actor: User,
    app_id: uuid.UUID,
    name: str | None = None,
    group_name: str | None = None,
    blurb: str | None = None,
    launch_uri: str | None = None,
    sort_order: int | None = None,
    is_active: bool | None = None,
) -> PlayApp:
    app = db.get(PlayApp, app_id)
    if app is None:
        raise PlayAppError(404, "App not found")
    if name is not None:
        app.name = _text(name, "Name")
    if group_name is not None:
        app.group_name = _group(group_name)
    if blurb is not None:
        app.blurb = _text(blurb, "Blurb", 80)
    if launch_uri is not None:
        app.launch_uri = _text(launch_uri, "Launch URI", 200)
    if sort_order is not None:
        app.sort_order = sort_order
    if is_active is not None:
        app.is_active = is_active
    record_audit(
        db,
        actor=actor,
        action="play_app.updated",
        entity_type="play_app",
        entity_id=str(app.id),
        detail=f"code={app.code}",
    )
    db.commit()
    db.refresh(app)
    return app


def _code(value: str) -> str:
    code = value.strip().lower()
    if not CODE.match(code):
        raise PlayAppError(422, "App code must be letters, numbers, dash, or underscore")
    return code


def _group(value: str) -> str:
    group = value.strip().lower()
    if group not in {"apps", "games"}:
        raise PlayAppError(422, "Group must be apps or games")
    return group


def _text(value: str, label: str, limit: int = 80) -> str:
    text = " ".join(value.split())
    if not text:
        raise PlayAppError(422, f"{label} is required")
    if len(text) > limit:
        raise PlayAppError(422, f"{label} is too long")
    return text
