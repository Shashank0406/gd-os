import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.identity import User
from app.models.play_app import PlayApp
from app.services.access import record_audit
from app.services.launch_targets import LaunchTargetError, validate_fields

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
    description: str | None = None,
    genre: str | None = None,
    publisher: str | None = None,
    cover_ref: str | None = None,
    executable_path: str | None = None,
    launch_arguments: str | None = None,
    working_directory: str | None = None,
    process_name: str | None = None,
    launch_kind: str = "protocol",
    account_mode: str = "own",
    save_allowlist: str | None = None,
) -> PlayApp:
    code = _code(code)
    group_name = _group(group_name)
    name = _text(name, "Name")
    blurb = _text(blurb, "Blurb", 80)
    launch_uri = _optional(launch_uri, "Launch URI", 200) or ""
    try:
        validate_fields(
            launch_kind=launch_kind,
            launch_uri=launch_uri,
            executable_path=executable_path,
            launch_arguments=launch_arguments,
            working_directory=working_directory,
            process_name=process_name,
            account_mode=account_mode,
        )
    except LaunchTargetError as exc:
        raise PlayAppError(exc.status_code, exc.detail) from exc
    if db.scalar(select(PlayApp.id).where(PlayApp.code == code)) is not None:
        raise PlayAppError(409, "That app code is already used")
    app = PlayApp(
        code=code,
        name=name,
        group_name=group_name,
        blurb=blurb,
        launch_uri=launch_uri or "local",
        sort_order=sort_order,
        is_active=True,
        description=_optional(description, "Description", 400),
        genre=_optional(genre, "Genre", 40),
        publisher=_optional(publisher, "Publisher", 80),
        cover_ref=_optional(cover_ref, "Cover", 200),
        executable_path=_optional(executable_path, "Executable", 260),
        launch_arguments=_optional(launch_arguments, "Arguments", 200),
        working_directory=_optional(working_directory, "Working directory", 260),
        process_name=_optional(process_name, "Process", 80),
        launch_kind=launch_kind.strip().lower(),
        account_mode=account_mode.strip().lower(),
        save_allowlist=_optional(save_allowlist, "Save folders", 500),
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
    description: str | None = None,
    genre: str | None = None,
    publisher: str | None = None,
    cover_ref: str | None = None,
    executable_path: str | None = None,
    launch_arguments: str | None = None,
    working_directory: str | None = None,
    process_name: str | None = None,
    launch_kind: str | None = None,
    account_mode: str | None = None,
    save_allowlist: str | None = None,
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
    if description is not None:
        app.description = _optional(description, "Description", 400)
    if genre is not None:
        app.genre = _optional(genre, "Genre", 40)
    if publisher is not None:
        app.publisher = _optional(publisher, "Publisher", 80)
    if cover_ref is not None:
        app.cover_ref = _optional(cover_ref, "Cover", 200)
    if executable_path is not None:
        app.executable_path = _optional(executable_path, "Executable", 260)
    if launch_arguments is not None:
        app.launch_arguments = _optional(launch_arguments, "Arguments", 200)
    if working_directory is not None:
        app.working_directory = _optional(working_directory, "Working directory", 260)
    if process_name is not None:
        app.process_name = _optional(process_name, "Process", 80)
    if launch_kind is not None:
        app.launch_kind = launch_kind.strip().lower()
    if account_mode is not None:
        app.account_mode = account_mode.strip().lower()
    if save_allowlist is not None:
        app.save_allowlist = _optional(save_allowlist, "Save folders", 500)
    try:
        validate_fields(
            launch_kind=app.launch_kind,
            launch_uri=app.launch_uri,
            executable_path=app.executable_path,
            launch_arguments=app.launch_arguments,
            working_directory=app.working_directory,
            process_name=app.process_name,
            account_mode=app.account_mode,
        )
    except LaunchTargetError as exc:
        db.expire(app)
        raise PlayAppError(exc.status_code, exc.detail) from exc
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


def _optional(value: str | None, label: str, limit: int) -> str | None:
    if value is None:
        return None
    text = " ".join(value.split())
    if not text:
        return None
    if len(text) > limit:
        raise PlayAppError(422, f"{label} is too long")
    return text
