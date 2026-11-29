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


class PlayAppIn(BaseModel):
    code: str
    name: str
    group: str
    blurb: str
    launch_uri: str
    sort_order: int = 50


class PlayAppPatch(BaseModel):
    name: str | None = None
    group: str | None = None
    blurb: str | None = None
    launch_uri: str | None = None
    sort_order: int | None = None
    is_active: bool | None = None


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
            )
        )
    )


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
            )
        )
    )
