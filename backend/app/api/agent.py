import base64
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_customer
from app.db.session import get_db
from app.models.customer import Customer
from app.services.agent import AgentError, heartbeat, identify_station, list_play_apps, play_view
from app.services.cloud_saves import SaveError
from app.services.sessions import SessionError, launch_app, player_login, player_logout

router = APIRouter(prefix="/agent", tags=["agent"])


class HeartbeatIn(BaseModel):
    mac_address: str
    hardware_uuid: str
    game_running: bool | None = None


class HeartbeatOut(BaseModel):
    station_code: str
    desired: str
    session_id: str | None
    server_time_utc: str
    launch: str | None = None
    launch_seq: int = 0
    launch_uri: str | None = None
    process_name: str | None = None


class PlayViewOut(BaseModel):
    station_code: str
    desired: str
    holder_name: str | None
    billing_mode: str | None
    hourly_rate_rupees: str | None
    billing_increment_seconds: int | None
    minimum_duration_seconds: int | None
    package_code: str | None
    package_price_rupees: str | None
    purchased_seconds: int | None
    remaining_seconds: int | None
    paused: bool
    screen_locked: bool
    pause_seconds: int | None
    paused_at_utc: str | None
    started_at_utc: str | None
    player_logged_in: bool = False
    clock_started: bool = False
    launched_app: str | None = None
    player_message: str | None
    final_amount_rupees: str | None
    amount_paid_rupees: str | None
    balance_rupees: str | None
    wallet_balance_rupees: str | None = None
    membership_name: str | None = None
    membership_ends_at_utc: str | None = None
    save_status: str | None = None
    just_play_message: str | None = None
    recent_codes: list[str] = []


def _call(action):
    try:
        return action()
    except AgentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/heartbeat", response_model=HeartbeatOut)
def agent_heartbeat(body: HeartbeatIn, db: Session = Depends(get_db)) -> HeartbeatOut:
    station, desired, session_id, launch, launch_seq, launch_uri, process_name = _call(
        lambda: heartbeat(
            db,
            mac_address=body.mac_address,
            hardware_uuid=body.hardware_uuid,
            game_running=body.game_running,
        )
    )
    return HeartbeatOut(
        station_code=station.code,
        desired=desired,
        session_id=session_id,
        server_time_utc=datetime.now(timezone.utc).isoformat(),
        launch=launch,
        launch_seq=launch_seq,
        launch_uri=launch_uri,
        process_name=process_name,
    )


class PlayAppOut(BaseModel):
    code: str
    name: str
    group: str
    blurb: str
    description: str | None = None
    genre: str | None = None
    publisher: str | None = None
    cover_ref: str | None = None
    executable_path: str | None = None
    launch_arguments: str | None = None
    working_directory: str | None = None
    process_name: str | None = None
    launch_kind: str = "protocol"
    launch_uri: str = ""
    account_mode: str = "own"
    installed: bool = True
    save_allowlist: str | None = None


@router.get("/apps", response_model=list[PlayAppOut])
def agent_apps(db: Session = Depends(get_db)) -> list[PlayAppOut]:
    return [
        PlayAppOut(
            code=item.code,
            name=item.name,
            group=item.group_name,
            blurb=item.blurb,
            description=item.description,
            genre=item.genre,
            publisher=item.publisher,
            cover_ref=item.cover_ref,
            executable_path=item.executable_path,
            launch_arguments=item.launch_arguments,
            working_directory=item.working_directory,
            process_name=item.process_name,
            launch_kind=item.launch_kind or "protocol",
            launch_uri=item.launch_uri or "",
            account_mode=item.account_mode or "own",
            installed=(item.launch_kind or "protocol") != "executable" or bool(item.executable_path),
            save_allowlist=item.save_allowlist,
        )
        for item in list_play_apps(db)
    ]


@router.post("/play", response_model=PlayViewOut)
def agent_play(body: HeartbeatIn, db: Session = Depends(get_db)) -> PlayViewOut:
    return PlayViewOut.model_validate(_call(lambda: play_view(db, mac_address=body.mac_address, hardware_uuid=body.hardware_uuid)))


class LaunchIn(HeartbeatIn):
    app: str


@router.post("/play/login", response_model=PlayViewOut)
def play_login(
    body: HeartbeatIn,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> PlayViewOut:
    try:
        station = identify_station(db, mac_address=body.mac_address, hardware_uuid=body.hardware_uuid)
        player_login(db, customer=customer, station=station)
    except AgentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except SessionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return PlayViewOut.model_validate(play_view(db, mac_address=body.mac_address, hardware_uuid=body.hardware_uuid))


@router.post("/play/logout", response_model=PlayViewOut)
def play_logout(
    body: HeartbeatIn,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> PlayViewOut:
    try:
        station = identify_station(db, mac_address=body.mac_address, hardware_uuid=body.hardware_uuid)
        player_logout(db, customer=customer, station=station)
    except AgentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except SessionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return PlayViewOut.model_validate(play_view(db, mac_address=body.mac_address, hardware_uuid=body.hardware_uuid))


@router.post("/play/launch", response_model=PlayViewOut)
def play_launch(
    body: LaunchIn,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> PlayViewOut:
    try:
        station = identify_station(db, mac_address=body.mac_address, hardware_uuid=body.hardware_uuid)
        play = player_login(db, customer=customer, station=station)
        launch_app(db, play, body.app)
    except AgentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except SessionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return PlayViewOut.model_validate(play_view(db, mac_address=body.mac_address, hardware_uuid=body.hardware_uuid))


class CleanupOut(BaseModel):
    processes: list[str]
    directories: list[str]


@router.get("/cleanup", response_model=CleanupOut)
def agent_cleanup(db: Session = Depends(get_db)) -> CleanupOut:
    from app.services.session_cleanup import list_rules

    rules = list_rules(db, active_only=True)
    return CleanupOut(
        processes=[item.value for item in rules if item.kind == "process"],
        directories=[item.value for item in rules if item.kind == "directory"],
    )


class SaveIn(BaseModel):
    game_code: str
    relative_path: str
    content_base64: str


class SaveOut(BaseModel):
    game_code: str
    relative_path: str
    byte_size: int


class SaveRootOut(BaseModel):
    game_code: str
    local_path: str


class SaveFileOut(BaseModel):
    game_code: str
    relative_path: str
    content_base64: str


class SavePullOut(BaseModel):
    roots: list[SaveRootOut]
    files: list[SaveFileOut]


class SavePushIn(HeartbeatIn):
    files: list[SaveIn]


@router.post("/saves/pull", response_model=SavePullOut)
def agent_pull_saves(body: HeartbeatIn, db: Session = Depends(get_db)) -> SavePullOut:
    from app.services.cloud_saves import local_roots, pull_bundle, station_customer

    try:
        customer = station_customer(db, mac_address=body.mac_address, hardware_uuid=body.hardware_uuid)
    except AgentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except SaveError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    packed = pull_bundle(db, customer)
    return SavePullOut(
        roots=[SaveRootOut(game_code=code, local_path=path) for code, path in local_roots(db)],
        files=[
            SaveFileOut(
                game_code=row.game_code,
                relative_path=row.relative_path,
                content_base64=base64.b64encode(content).decode("ascii"),
            )
            for row, content in packed
        ],
    )


@router.post("/saves/push", response_model=list[SaveOut])
def agent_push_saves(body: SavePushIn, db: Session = Depends(get_db)) -> list[SaveOut]:
    from app.services.cloud_saves import put_save, station_customer

    try:
        customer = station_customer(db, mac_address=body.mac_address, hardware_uuid=body.hardware_uuid)
    except AgentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except SaveError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    saved: list[SaveOut] = []
    for item in body.files:
        try:
            content = base64.b64decode(item.content_base64, validate=True)
        except Exception as exc:
            raise HTTPException(status_code=422, detail="Save content is not valid") from exc
        try:
            row = put_save(
                db,
                customer=customer,
                game_code=item.game_code,
                relative_path=item.relative_path,
                content=content,
            )
        except SaveError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
        saved.append(SaveOut(game_code=row.game_code, relative_path=row.relative_path, byte_size=row.byte_size))
    return saved


@router.get("/saves", response_model=list[SaveOut])
def agent_saves(
    game_code: str,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> list[SaveOut]:
    from app.services.cloud_saves import SaveError, list_saves

    try:
        rows = list_saves(db, customer=customer, game_code=game_code)
    except SaveError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return [SaveOut(game_code=row.game_code, relative_path=row.relative_path, byte_size=row.byte_size) for row in rows]


@router.post("/saves", response_model=SaveOut)
def agent_put_save(
    body: SaveIn,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> SaveOut:
    from app.services.cloud_saves import SaveError, put_save

    try:
        content = base64.b64decode(body.content_base64, validate=True)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Save content is not valid") from exc
    try:
        row = put_save(
            db,
            customer=customer,
            game_code=body.game_code,
            relative_path=body.relative_path,
            content=content,
        )
    except SaveError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return SaveOut(game_code=row.game_code, relative_path=row.relative_path, byte_size=row.byte_size)


@router.get("/saves/file")
def agent_read_save(
    game_code: str,
    relative_path: str,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
):
    from fastapi.responses import Response

    from app.services.cloud_saves import SaveError, read_save

    try:
        content = read_save(db, customer=customer, game_code=game_code, relative_path=relative_path)
    except SaveError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return Response(content=content, media_type="application/octet-stream")
