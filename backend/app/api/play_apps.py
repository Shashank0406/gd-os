import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.db.session import get_db
from app.models.identity import User
from app.models.play_app import PlayApp
from app.services.play_apps import PlayAppError, create_app, list_all, update_app

router = APIRouter(prefix="/play-apps", tags=["play-apps"])


class PlayAppOut(BaseModel):
    id: str
    code: str
    name: str
    group: str
    blurb: str
    launch_uri: str
    sort_order: int
    is_active: bool
    description: str | None = None
    genre: str | None = None
    publisher: str | None = None
    cover_ref: str | None = None
    executable_path: str | None = None
    launch_arguments: str | None = None
    working_directory: str | None = None
    process_name: str | None = None
    launch_kind: str = "protocol"
    account_mode: str = "own"
    save_allowlist: str | None = None


class PlayAppIn(BaseModel):
    code: str
    name: str
    group: str
    blurb: str
    launch_uri: str = ""
    sort_order: int = 50
    description: str | None = None
    genre: str | None = None
    publisher: str | None = None
    cover_ref: str | None = None
    executable_path: str | None = None
    launch_arguments: str | None = None
    working_directory: str | None = None
    process_name: str | None = None
    launch_kind: str = "protocol"
    account_mode: str = "own"
    save_allowlist: str | None = None


class PlayAppPatch(BaseModel):
    name: str | None = None
    group: str | None = None
    blurb: str | None = None
    launch_uri: str | None = None
    sort_order: int | None = None
    is_active: bool | None = None
    description: str | None = None
    genre: str | None = None
    publisher: str | None = None
    cover_ref: str | None = None
    executable_path: str | None = None
    launch_arguments: str | None = None
    working_directory: str | None = None
    process_name: str | None = None
    launch_kind: str | None = None
    account_mode: str | None = None
    save_allowlist: str | None = None


def _out(item: PlayApp) -> PlayAppOut:
    return PlayAppOut(
        id=str(item.id),
        code=item.code,
        name=item.name,
        group=item.group_name,
        blurb=item.blurb,
        launch_uri=item.launch_uri,
        sort_order=item.sort_order,
        is_active=item.is_active,
        description=item.description,
        genre=item.genre,
        publisher=item.publisher,
        cover_ref=item.cover_ref,
        executable_path=item.executable_path,
        launch_arguments=item.launch_arguments,
        working_directory=item.working_directory,
        process_name=item.process_name,
        launch_kind=item.launch_kind,
        account_mode=item.account_mode,
        save_allowlist=item.save_allowlist,
    )


def _call(action):
    try:
        return action()
    except PlayAppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("", response_model=list[PlayAppOut])
def list_play_apps(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("pricing.read")),
) -> list[PlayAppOut]:
    return [_out(item) for item in list_all(db)]


@router.post("", response_model=PlayAppOut, status_code=201)
def add_play_app(
    body: PlayAppIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("pricing.write")),
) -> PlayAppOut:
    return _out(
        _call(
            lambda: create_app(
                db,
                actor=actor,
                code=body.code,
                name=body.name,
                group_name=body.group,
                blurb=body.blurb,
                launch_uri=body.launch_uri,
                sort_order=body.sort_order,
                description=body.description,
                genre=body.genre,
                publisher=body.publisher,
                cover_ref=body.cover_ref,
                executable_path=body.executable_path,
                launch_arguments=body.launch_arguments,
                working_directory=body.working_directory,
                process_name=body.process_name,
                launch_kind=body.launch_kind,
                account_mode=body.account_mode,
                save_allowlist=body.save_allowlist,
            )
        )
    )


class VenueIn(BaseModel):
    launcher: str
    label: str
    secret: str


class VenueOut(BaseModel):
    id: str
    launcher: str
    label: str
    status: str
    station_code: str | None = None
    game_code: str | None = None


class CleanupIn(BaseModel):
    kind: str
    value: str


class CleanupRuleOut(BaseModel):
    id: str
    kind: str
    value: str
    is_active: bool


@router.get("/venue-accounts", response_model=list[VenueOut])
def venue_accounts(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("pricing.read")),
) -> list[VenueOut]:
    from app.services.venue_accounts import list_accounts

    return [VenueOut.model_validate(item) for item in list_accounts(db)]


@router.post("/venue-accounts", response_model=VenueOut, status_code=201)
def add_venue_account(
    body: VenueIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("pricing.write")),
) -> VenueOut:
    from app.services.venue_accounts import VenueError, store_account

    try:
        row = store_account(db, actor=actor, launcher=body.launcher, label=body.label, secret=body.secret)
    except VenueError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return VenueOut(id=str(row.id), launcher=row.launcher, label=row.label, status=row.status)


@router.get("/cleanup-rules", response_model=list[CleanupRuleOut])
def cleanup_rules(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("pricing.read")),
) -> list[CleanupRuleOut]:
    from app.services.session_cleanup import list_rules

    return [
        CleanupRuleOut(id=str(item.id), kind=item.kind, value=item.value, is_active=item.is_active)
        for item in list_rules(db)
    ]


@router.post("/cleanup-rules", response_model=CleanupRuleOut, status_code=201)
def add_cleanup_rule(
    body: CleanupIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("pricing.write")),
) -> CleanupRuleOut:
    from app.services.session_cleanup import CleanupError, add_rule

    try:
        row = add_rule(db, actor=actor, kind=body.kind, value=body.value)
    except CleanupError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return CleanupRuleOut(id=str(row.id), kind=row.kind, value=row.value, is_active=row.is_active)


@router.patch("/{app_id}", response_model=PlayAppOut)
def patch_play_app(
    app_id: uuid.UUID,
    body: PlayAppPatch,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("pricing.write")),
) -> PlayAppOut:
    return _out(
        _call(
            lambda: update_app(
                db,
                actor=actor,
                app_id=app_id,
                name=body.name,
                group_name=body.group,
                blurb=body.blurb,
                launch_uri=body.launch_uri,
                sort_order=body.sort_order,
                is_active=body.is_active,
                description=body.description,
                genre=body.genre,
                publisher=body.publisher,
                cover_ref=body.cover_ref,
                executable_path=body.executable_path,
                launch_arguments=body.launch_arguments,
                working_directory=body.working_directory,
                process_name=body.process_name,
                launch_kind=body.launch_kind,
                account_mode=body.account_mode,
                save_allowlist=body.save_allowlist,
            )
        )
    )
