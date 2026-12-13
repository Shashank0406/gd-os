from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.enums import BillingMode, PaymentMethod, SessionStatus, StationStatus
from app.services.access import create_user
from app.services.customers import register_customer
from app.models.station import Station
from sqlalchemy import select
from app.models.play_session import PlaySession
from app.services.sessions import SessionError, end_session, move_session, pause_session, player_login, set_player_message, start_session
from app.services.time_ledger import recharge
from tests.staff_client import TEST_PASSWORD, staff_client

PLAYER_PASSWORD = "player-pass-1"


def test_a_customer_sees_only_their_open_session(db) -> None:
    seed(db)
    staff = create_user(
        db,
        username="play-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    player = register_customer(
        db,
        username="play.view",
        password=PLAYER_PASSWORD,
        display_name="Play View",
        mobile="9876500011",
    )
    other = register_customer(
        db,
        username="play.other",
        password=PLAYER_PASSWORD,
        display_name="Other",
        mobile="9876500012",
    )
    play = start_session(
        db,
        station_code="PC-12",
        staff=staff,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(player.id),
        now=datetime.now(timezone.utc),
    )

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    try:
        signed_in = client.post("/customers/login", json={"username": "play.view", "password": PLAYER_PASSWORD})
        token = signed_in.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        mine = client.get("/sessions/mine", headers=headers)
        active = client.get("/sessions/active", headers=headers)
        other_login = client.post("/customers/login", json={"username": "play.other", "password": PLAYER_PASSWORD})
        other_mine = client.get(
            "/sessions/mine",
            headers={"Authorization": f"Bearer {other_login.json()['access_token']}"},
        )
        start_denied = client.post(
            "/sessions",
            headers=headers,
            json={"station_code": "PC-11", "billing_mode": "ACCOUNT_TIME", "customer_id": str(player.id)},
        )
    finally:
        app.dependency_overrides.clear()

    assert signed_in.status_code == 200
    assert mine.status_code == 200, mine.text
    body = mine.json()
    assert body["station_code"] == "PC-12"
    assert body["billing_mode"] == "ACCOUNT_TIME"
    assert body["hourly_rate_rupees"] == "200.00"
    assert body["balance_rupees"] == "0.00"
    assert body["billing_increment_seconds"] == 60
    assert body["started_at_utc"]
    assert active.status_code == 401
    assert other_mine.status_code == 404
    assert start_denied.status_code == 401
    assert other.id is not None

    with staff_client(db, "CASHIER", "play-till") as till:
        staff_mine = till.get("/sessions/mine")
    assert staff_mine.status_code == 401

    end_session(db, session_id=str(play.id), staff=staff, now=datetime.now(timezone.utc))
    app.dependency_overrides[get_db] = override_db
    try:
        after = client.get("/sessions/mine", headers=headers)
    finally:
        app.dependency_overrides.clear()
    assert after.status_code == 404


MAC = "aa:bb:cc:dd:ee:31"
HARDWARE = "33333333-3333-4333-8333-333333333333"


def test_station_play_follows_a_guest_session(db) -> None:
    seed(db)
    cashier = create_user(
        db,
        username="station-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    with staff_client(db, "MANAGER", "station-pair") as client:
        paired = client.post("/stations/PC-01/agent", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
    assert paired.status_code == 201, paired.text

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    probe = TestClient(app)
    try:
        missing = probe.post(
            "/agent/play",
            json={"mac_address": "aa:bb:cc:dd:ee:99", "hardware_uuid": HARDWARE},
        )
        waiting = probe.post("/agent/play", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        guest = register_customer(
            db,
            username="floor.guest",
            password=PLAYER_PASSWORD,
            display_name="Floor guest",
            mobile="9876500013",
        )
        recharge(db, customer_id=str(guest.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)
        play = start_session(
            db,
            station_code="PC-01",
            staff=cashier,
            billing_mode=BillingMode.ACCOUNT_TIME,
            customer_id=str(guest.id),
            now=datetime.now(timezone.utc),
        )
        station = db.scalar(select(Station).where(Station.code == "PC-01"))
        player_login(db, customer=guest, station=station)
        open_play = probe.post("/agent/play", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        set_player_message(db, session_id=str(play.id), staff=cashier, text="Come to the desk.")
        noted = probe.post("/agent/play", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        pause_session(db, session_id=str(play.id), staff=cashier)
        paused_play = probe.post("/agent/play", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        move_session(db, session_id=str(play.id), staff=cashier, station_code="PC-02")
        after_move = probe.post("/agent/play", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        end_session(db, session_id=str(play.id), staff=cashier, now=datetime.now(timezone.utc))
        closed = probe.post("/agent/play", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
    finally:
        app.dependency_overrides.clear()

    assert missing.status_code == 409
    assert waiting.status_code == 200
    assert waiting.json()["station_code"] == "PC-01"
    assert waiting.json()["desired"] == "LOCK"
    assert waiting.json()["holder_name"] is None
    assert open_play.status_code == 200
    assert open_play.json()["desired"] == "UNLOCK"
    assert open_play.json()["holder_name"] == "Floor guest"
    assert open_play.json()["balance_rupees"] == "0.00"
    assert open_play.json()["billing_increment_seconds"] == 60
    assert open_play.json()["started_at_utc"]
    assert noted.json()["player_message"] == "Come to the desk."
    assert paused_play.json()["desired"] == "LOCK"
    assert paused_play.json()["paused"] is True
    assert paused_play.json()["holder_name"] == "Floor guest"
    assert after_move.json()["desired"] == "LOCK"
    assert after_move.json()["holder_name"] is None
    assert closed.json()["desired"] == "LOCK"
    assert closed.json()["holder_name"] is None


def test_play_login_names_the_pc_that_already_holds_the_account(db) -> None:
    seed(db)
    staff = create_user(
        db,
        username="play-held",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    player = register_customer(
        db,
        username="play.held",
        password=PLAYER_PASSWORD,
        display_name="Held",
        mobile="9876500013",
    )
    start_session(
        db,
        station_code="PC-02",
        staff=staff,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(player.id),
        now=datetime.now(timezone.utc),
    )
    other = db.scalar(select(Station).where(Station.code == "PC-03"))
    with pytest.raises(SessionError) as raised:
        player_login(db, customer=player, station=other)
    assert raised.value.status_code == 409
    assert raised.value.detail == "This account is already on PC-02"


def test_play_sign_in_starts_the_pc_session_and_sign_out_ends_it(db) -> None:
    seed(db)
    player = register_customer(
        db,
        username="play.cycle",
        password=PLAYER_PASSWORD,
        display_name="Cycle",
        mobile="9876500014",
    )
    other = register_customer(
        db,
        username="play.cycle.other",
        password=PLAYER_PASSWORD,
        display_name="Other cycle",
        mobile="9876500015",
    )
    cashier = create_user(
        db,
        username="play-cycle-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    recharge(db, customer_id=str(player.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)
    mac = "aa:bb:cc:dd:ee:51"
    hardware = "55555555-5555-4555-8555-555555555555"
    with staff_client(db, "MANAGER", "play-cycle-pair") as client:
        paired = client.post("/stations/PC-05/agent", json={"mac_address": mac, "hardware_uuid": hardware})
    assert paired.status_code == 201, paired.text

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    probe = TestClient(app)
    body = {"mac_address": mac, "hardware_uuid": hardware}
    try:
        token = probe.post("/customers/login", json={"username": "play.cycle", "password": PLAYER_PASSWORD}).json()[
            "access_token"
        ]
        other_token = probe.post(
            "/customers/login",
            json={"username": "play.cycle.other", "password": PLAYER_PASSWORD},
        ).json()["access_token"]
        started = probe.post("/agent/play/login", headers={"Authorization": f"Bearer {token}"}, json=body)
        denied = probe.post("/agent/play/logout", json=body)
        stolen = probe.post(
            "/agent/play/logout",
            headers={"Authorization": f"Bearer {other_token}"},
            json=body,
        )
        ended = probe.post("/agent/play/logout", headers={"Authorization": f"Bearer {token}"}, json=body)
        again = probe.post("/agent/play/logout", headers={"Authorization": f"Bearer {token}"}, json=body)
    finally:
        app.dependency_overrides.clear()

    station = db.scalar(select(Station).where(Station.code == "PC-05"))
    db.refresh(station)
    play = db.scalar(select(PlaySession).where(PlaySession.station_id == station.id).order_by(PlaySession.started_at.desc()))
    assert started.status_code == 200, started.text
    assert started.json()["holder_name"] == "Cycle"
    assert started.json()["player_logged_in"] is True
    assert started.json()["clock_started"] is True
    assert started.json()["desired"] == "UNLOCK"
    assert denied.status_code == 401
    assert stolen.status_code == 409
    assert ended.status_code == 200, ended.text
    assert ended.json()["holder_name"] is None
    assert ended.json()["player_logged_in"] is False
    assert ended.json()["desired"] == "LOCK"
    assert again.status_code == 200, again.text
    assert station.status == StationStatus.AVAILABLE
    assert play is not None
    assert play.status == SessionStatus.ENDED


def test_play_client_can_register_then_start_the_pc_session(db) -> None:
    seed(db)
    mac = "aa:bb:cc:dd:ee:61"
    hardware = "66666666-6666-4666-8666-666666666666"
    with staff_client(db, "MANAGER", "play-register-pair") as client:
        paired = client.post("/stations/PC-06/agent", json={"mac_address": mac, "hardware_uuid": hardware})
    assert paired.status_code == 201, paired.text

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    probe = TestClient(app)
    body = {"mac_address": mac, "hardware_uuid": hardware}
    try:
        created = probe.post(
            "/customers/register",
            json={
                "username": "play.register",
                "password": PLAYER_PASSWORD,
                "display_name": "Register",
                "mobile": "9876500016",
            },
        )
        token = created.json()["access_token"]
        claimed = probe.post("/agent/play/login", headers={"Authorization": f"Bearer {token}"}, json=body)
    finally:
        app.dependency_overrides.clear()

    assert created.status_code == 201, created.text
    assert created.json()["customer"]["has_password"] is True
    assert claimed.status_code == 200, claimed.text
    assert claimed.json()["holder_name"] == "Register"
    assert claimed.json()["player_logged_in"] is True
    assert claimed.json()["remaining_seconds"] == 0
