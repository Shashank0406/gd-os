import base64
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.enums import BillingMode, PaymentMethod
from app.models.play_app import PlayApp
from app.models.station import Station
from app.models.venue import VenueCheckout
from app.services.access import create_user
from app.services.customers import register_customer
from app.services.launch_targets import LaunchTargetError, validate_launch
from app.services.play_apps import create_app, update_app
from app.services.session_cleanup import CleanupError, add_rule
from app.services.sessions import SessionError, launch_app, player_login, start_session
from app.services.time_ledger import recharge
from app.services.venue_accounts import list_accounts, note_heartbeat, release_checkout, store_account
from tests.staff_client import TEST_PASSWORD, staff_client

PLAYER_PASSWORD = "player-pass-1"
MAC = "aa:bb:cc:dd:ee:41"
HARDWARE = "44444444-4444-4444-8444-444444444444"


def test_launch_allowlist_rejects_shell_and_missing_exe(db) -> None:
    seed(db)
    admin = create_user(
        db,
        username="phase-admin",
        password=TEST_PASSWORD,
        display_name="Admin",
        role_name="SUPER_ADMIN",
        actor=None,
        bootstrap=True,
    )
    with pytest.raises(Exception) as blocked:
        create_app(
            db,
            actor=admin,
            code="shell",
            name="Shell",
            group_name="apps",
            blurb="No",
            launch_uri="cmd.exe /c calc",
        )
    assert getattr(blocked.value, "status_code", None) == 422
    obs = db.scalar(select(PlayApp).where(PlayApp.code == "obs"))
    assert obs is not None
    with pytest.raises(LaunchTargetError):
        validate_launch(obs)
    steam = db.scalar(select(PlayApp).where(PlayApp.code == "steam"))
    assert validate_launch(steam).startswith("steam://")


def test_player_cannot_send_remaining_time(db) -> None:
    seed(db)
    cashier = create_user(
        db,
        username="phase-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    player = register_customer(
        db,
        username="phase.player",
        password=PLAYER_PASSWORD,
        display_name="Phase",
        mobile="9876500041",
    )
    recharge(db, customer_id=str(player.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)
    with staff_client(db, "MANAGER", "phase-pair") as client:
        paired = client.post("/stations/PC-01/agent", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
    assert paired.status_code == 201, paired.text

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    probe = TestClient(app)
    try:
        signed = probe.post("/customers/login", json={"username": "phase.player", "password": PLAYER_PASSWORD})
        token = signed.json()["access_token"]
        probe.headers["Authorization"] = f"Bearer {token}"
        view = probe.post(
            "/agent/play/login",
            json={"mac_address": MAC, "hardware_uuid": HARDWARE, "remaining_seconds": 1},
        )
    finally:
        app.dependency_overrides.clear()
    assert view.status_code == 200, view.text
    assert view.json()["remaining_seconds"] > 1
    assert view.json()["wallet_balance_rupees"] == "0.00"
    assert "PC time" not in (view.json()["wallet_balance_rupees"] or "")


def test_just_play_checkout_hides_the_secret_and_releases_when_the_game_is_gone(db, monkeypatch) -> None:
    monkeypatch.setenv("VENUE_SECRET_KEY", "venue-test-key-not-logged")
    seed(db)
    admin = create_user(
        db,
        username="venue-admin",
        password=TEST_PASSWORD,
        display_name="Admin",
        role_name="SUPER_ADMIN",
        actor=None,
        bootstrap=True,
    )
    cashier = create_user(
        db,
        username="venue-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    stored = store_account(db, actor=admin, launcher="steam", label="Desk 1", secret="steam-password-should-stay")
    listed = list_accounts(db)
    assert listed[0]["label"] == "Desk 1"
    assert "steam-password-should-stay" not in str(listed)
    assert stored.secret_ciphertext != "steam-password-should-stay"
    player = register_customer(
        db,
        username="venue.player",
        password=PLAYER_PASSWORD,
        display_name="Venue",
        mobile="9876500042",
    )
    recharge(db, customer_id=str(player.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)
    update_app(db, actor=admin, app_id=_app(db, "steam").id, account_mode="just_play")
    with staff_client(db, "MANAGER", "venue-pair") as client:
        assert client.post("/stations/PC-01/agent", json={"mac_address": MAC, "hardware_uuid": HARDWARE}).status_code == 201
    station = db.scalar(select(Station).where(Station.code == "PC-01"))
    play = start_session(
        db,
        station_code="PC-01",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(player.id),
        now=datetime.now(timezone.utc),
    )
    player_login(db, customer=player, station=station)
    launch_app(db, play, "steam")
    open_row = db.scalar(select(VenueCheckout).where(VenueCheckout.released_at.is_(None)))
    assert open_row is not None
    assert open_row.game_code == "steam"
    note_heartbeat(db, station=station, game_running=False)
    db.refresh(open_row)
    assert open_row.released_at is not None
    again = release_checkout(db, open_row.id)
    assert again.released_at == open_row.released_at


def test_a_second_open_checkout_for_one_account_is_rejected(db, monkeypatch) -> None:
    monkeypatch.setenv("VENUE_SECRET_KEY", "venue-test-key")
    seed(db)
    admin = create_user(
        db,
        username="race-admin",
        password=TEST_PASSWORD,
        display_name="Admin",
        role_name="SUPER_ADMIN",
        actor=None,
        bootstrap=True,
    )
    account = store_account(db, actor=admin, launcher="epic", label="Desk 2", secret="hidden")
    station = db.scalar(select(Station).where(Station.code == "PC-01"))
    moment = datetime.now(timezone.utc)
    db.add(
        VenueCheckout(
            account_id=account.id,
            station_id=station.id,
            game_code="epic",
            checked_out_at=moment,
            last_seen_at=moment,
        )
    )
    db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(
                VenueCheckout(
                    account_id=account.id,
                    station_id=station.id,
                    game_code="epic",
                    checked_out_at=moment,
                    last_seen_at=moment,
                )
            )
            db.flush()


def test_stale_checkout_releases_when_the_pc_stops_heartbeating(db, monkeypatch) -> None:
    monkeypatch.setenv("VENUE_SECRET_KEY", "venue-test-key")
    seed(db)
    admin = create_user(
        db,
        username="stale-admin",
        password=TEST_PASSWORD,
        display_name="Admin",
        role_name="SUPER_ADMIN",
        actor=None,
        bootstrap=True,
    )
    account = store_account(db, actor=admin, launcher="riot", label="Desk 3", secret="hidden")
    first = db.scalar(select(Station).where(Station.code == "PC-01"))
    second = db.scalar(select(Station).where(Station.code == "PC-02"))
    moment = datetime.now(timezone.utc)
    row = VenueCheckout(
        account_id=account.id,
        station_id=first.id,
        game_code="riot",
        checked_out_at=moment - timedelta(hours=1),
        last_seen_at=moment - timedelta(hours=1),
    )
    db.add(row)
    db.flush()
    note_heartbeat(db, station=second, game_running=None, now=moment)
    db.refresh(row)
    assert row.released_at is not None


def test_cleanup_rejects_broad_directories(db) -> None:
    seed(db)
    admin = create_user(
        db,
        username="clean-admin",
        password=TEST_PASSWORD,
        display_name="Admin",
        role_name="SUPER_ADMIN",
        actor=None,
        bootstrap=True,
    )
    with pytest.raises(CleanupError):
        add_rule(db, actor=admin, kind="directory", value=r"C:\Users\Player\Documents")
    with pytest.raises(CleanupError):
        add_rule(db, actor=admin, kind="directory", value=r"C:\Users\Player\AppData")
    kept = add_rule(
        db,
        actor=admin,
        kind="directory",
        value=r"C:\Users\Player\AppData\Local\Temp\gdos",
    )
    assert kept.is_active is True
    process = add_rule(db, actor=admin, kind="process", value="chrome")
    assert process.kind == "process"


def test_cloud_saves_stay_on_the_customer_and_reject_traversal(db, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("GD_OS_SAVE_ROOT", str(tmp_path))
    seed(db)
    admin = create_user(
        db,
        username="save-admin",
        password=TEST_PASSWORD,
        display_name="Admin",
        role_name="SUPER_ADMIN",
        actor=None,
        bootstrap=True,
    )
    update_app(db, actor=admin, app_id=_app(db, "cs2").id, save_allowlist="saves")
    cashier = create_user(
        db,
        username="save-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    owner = register_customer(
        db,
        username="save.owner",
        password=PLAYER_PASSWORD,
        display_name="Owner",
        mobile="9876500043",
    )
    other = register_customer(
        db,
        username="save.other",
        password=PLAYER_PASSWORD,
        display_name="Other",
        mobile="9876500044",
    )
    recharge(db, customer_id=str(owner.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    probe = TestClient(app)
    try:
        owner_token = probe.post(
            "/customers/login",
            json={"username": "save.owner", "password": PLAYER_PASSWORD},
        ).json()["access_token"]
        other_token = probe.post(
            "/customers/login",
            json={"username": "save.other", "password": PLAYER_PASSWORD},
        ).json()["access_token"]
        probe.headers["Authorization"] = f"Bearer {owner_token}"
        saved = probe.post(
            "/agent/saves",
            json={
                "game_code": "cs2",
                "relative_path": "saves/slot.txt",
                "content_base64": base64.b64encode(b"owner-save").decode("ascii"),
            },
        )
        escaped = probe.post(
            "/agent/saves",
            json={
                "game_code": "cs2",
                "relative_path": "../saves/slot.txt",
                "content_base64": base64.b64encode(b"nope").decode("ascii"),
            },
        )
        probe.headers["Authorization"] = f"Bearer {other_token}"
        stolen = probe.get("/agent/saves/file", params={"game_code": "cs2", "relative_path": "saves/slot.txt"})
        probe.headers["Authorization"] = f"Bearer {owner_token}"
        loaded = probe.get("/agent/saves/file", params={"game_code": "cs2", "relative_path": "saves/slot.txt"})
    finally:
        app.dependency_overrides.clear()
    assert saved.status_code == 200, saved.text
    assert escaped.status_code == 422
    assert stolen.status_code == 404
    assert loaded.status_code == 200
    assert loaded.content == b"owner-save"
    assert not (tmp_path / "escape.txt").exists()


def test_a_bad_launch_target_is_not_queued(db) -> None:
    seed(db)
    cashier = create_user(
        db,
        username="bad-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    admin = create_user(
        db,
        username="bad-admin",
        password=TEST_PASSWORD,
        display_name="Admin",
        role_name="SUPER_ADMIN",
        actor=None,
        bootstrap=True,
    )
    player = register_customer(
        db,
        username="bad.launch",
        password=PLAYER_PASSWORD,
        display_name="Bad",
        mobile="9876500045",
    )
    recharge(db, customer_id=str(player.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)
    chrome = _app(db, "chrome")
    update_app(
        db,
        actor=admin,
        app_id=chrome.id,
        is_active=True,
        launch_kind="executable",
        executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    )
    # The server accepts a safe path. The PC reports it missing when the file is absent.
    # An unsafe path is rejected here.
    with pytest.raises(Exception) as blocked:
        update_app(db, actor=admin, app_id=chrome.id, executable_path=r"C:\Windows\System32\cmd.exe")
    assert getattr(blocked.value, "status_code", None) == 422
    station = db.scalar(select(Station).where(Station.code == "PC-01"))
    play = start_session(
        db,
        station_code="PC-01",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(player.id),
        now=datetime.now(timezone.utc),
    )
    player_login(db, customer=player, station=station)
    empty = _app(db, "obs")
    update_app(db, actor=admin, app_id=empty.id, is_active=True, launch_kind="executable")
    with pytest.raises(SessionError) as missing:
        launch_app(db, play, "obs")
    assert missing.value.status_code == 422


def test_recent_launches_stay_on_that_account(db) -> None:
    seed(db)
    cashier = create_user(
        db,
        username="recent-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    player = register_customer(
        db,
        username="recent.player",
        password=PLAYER_PASSWORD,
        display_name="Recent",
        mobile="9876500046",
    )
    other = register_customer(
        db,
        username="recent.other",
        password=PLAYER_PASSWORD,
        display_name="Other",
        mobile="9876500047",
    )
    recharge(db, customer_id=str(player.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)
    station = db.scalar(select(Station).where(Station.code == "PC-04"))
    play = start_session(
        db,
        station_code="PC-04",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(player.id),
        now=datetime.now(timezone.utc),
    )
    player_login(db, customer=player, station=station)
    launch_app(db, play, "cs2")
    launch_app(db, play, "dota2")
    from app.services.sessions import recent_codes

    assert recent_codes(db, player.id)[:2] == ["dota2", "cs2"]
    launch_app(db, play, "cs2")
    assert recent_codes(db, player.id)[0] == "cs2"
    assert recent_codes(db, other.id) == []


def test_station_save_sync_stays_on_the_signed_in_account(db, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("GD_OS_SAVE_ROOT", str(tmp_path))
    seed(db)
    cashier = create_user(
        db,
        username="sync-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    owner = register_customer(
        db,
        username="sync.owner",
        password=PLAYER_PASSWORD,
        display_name="Owner",
        mobile="9876500051",
    )
    other = register_customer(
        db,
        username="sync.other",
        password=PLAYER_PASSWORD,
        display_name="Other",
        mobile="9876500052",
    )
    recharge(db, customer_id=str(owner.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)
    recharge(db, customer_id=str(other.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)
    mac = "aa:bb:cc:dd:ee:51"
    hardware = "55555555-5555-4555-8555-555555555555"
    with staff_client(db, "MANAGER", "sync-pair") as client:
        paired = client.post("/stations/PC-02/agent", json={"mac_address": mac, "hardware_uuid": hardware})
    assert paired.status_code == 201, paired.text

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    probe = TestClient(app)
    body = {"mac_address": mac, "hardware_uuid": hardware}
    try:
        waiting = probe.post("/agent/saves/pull", json=body)
        owner_token = probe.post(
            "/customers/login",
            json={"username": "sync.owner", "password": PLAYER_PASSWORD},
        ).json()["access_token"]
        other_token = probe.post(
            "/customers/login",
            json={"username": "sync.other", "password": PLAYER_PASSWORD},
        ).json()["access_token"]
        probe.headers["Authorization"] = f"Bearer {owner_token}"
        signed = probe.post("/agent/play/login", json=body)
        pushed = probe.post(
            "/agent/saves/push",
            json={
                **body,
                "files": [
                    {
                        "game_code": "cs2",
                        "relative_path": "0/1510/730/local/cfg/cs2_video.txt",
                        "content_base64": base64.b64encode(b"owner-cs2").decode("ascii"),
                    }
                ],
            },
        )
        pulled = probe.post("/agent/saves/pull", json=body)
        probe.post("/agent/play/logout", json=body)
        probe.headers["Authorization"] = f"Bearer {other_token}"
        probe.post("/agent/play/login", json=body)
        other_pull = probe.post("/agent/saves/pull", json=body)
    finally:
        app.dependency_overrides.clear()
    assert waiting.status_code == 409
    assert signed.status_code == 200, signed.text
    assert pushed.status_code == 200, pushed.text
    assert pulled.status_code == 200, pulled.text
    assert any("userdata" in item["local_path"] for item in pulled.json()["roots"])
    assert pulled.json()["files"][0]["content_base64"] == base64.b64encode(b"owner-cs2").decode("ascii")
    assert other_pull.status_code == 200, other_pull.text
    assert other_pull.json()["files"] == []


def _app(db, code: str) -> PlayApp:
    row = db.scalar(select(PlayApp).where(PlayApp.code == code))
    assert row is not None
    return row
