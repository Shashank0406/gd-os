from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.enums import PaymentMethod
from app.models.play_session import PlaySession
from app.models.station import Station
from app.services.access import create_user
from app.services.customers import register_customer
from app.services.time_ledger import recharge
from tests.staff_client import TEST_PASSWORD, staff_client

PLAYER_PASSWORD = "player-pass-1"


def test_player_can_lock_the_pc_and_unlock_with_the_password(db) -> None:
    seed(db)
    player = register_customer(
        db,
        username="play.lock",
        password=PLAYER_PASSWORD,
        display_name="Lock Player",
        mobile="9876500091",
    )
    other = register_customer(
        db,
        username="play.lock.other",
        password=PLAYER_PASSWORD,
        display_name="Other Lock",
        mobile="9876500092",
    )
    cashier = create_user(
        db,
        username="play-lock-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    recharge(db, customer_id=str(player.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)
    mac = "aa:bb:cc:dd:ee:91"
    hardware = "91919191-9191-4919-8919-919191919191"
    with staff_client(db, "MANAGER", "play-lock-pair") as client:
        paired = client.post("/stations/PC-07/agent", json={"mac_address": mac, "hardware_uuid": hardware})
    assert paired.status_code == 201, paired.text

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    probe = TestClient(app)
    body = {"mac_address": mac, "hardware_uuid": hardware}
    try:
        token = probe.post("/customers/login", json={"username": "play.lock", "password": PLAYER_PASSWORD}).json()[
            "access_token"
        ]
        other_token = probe.post(
            "/customers/login",
            json={"username": "play.lock.other", "password": PLAYER_PASSWORD},
        ).json()["access_token"]
        started = probe.post("/agent/play/login", headers={"Authorization": f"Bearer {token}"}, json=body)
        locked = probe.post("/agent/play/lock", headers={"Authorization": f"Bearer {token}"}, json=body)
        still_in = probe.post("/agent/play", json=body)
        launch = probe.post(
            "/agent/play/launch",
            headers={"Authorization": f"Bearer {token}"},
            json={**body, "app": "steam"},
        )
        stolen = probe.post("/agent/play/unlock", headers={"Authorization": f"Bearer {other_token}"}, json=body)
        again = probe.post("/customers/login", json={"username": "play.lock", "password": PLAYER_PASSWORD})
        unlocked = probe.post(
            "/agent/play/unlock",
            headers={"Authorization": f"Bearer {again.json()['access_token']}"},
            json=body,
        )
        beat = probe.post("/agent/heartbeat", json=body)
    finally:
        app.dependency_overrides.clear()

    station = db.scalar(select(Station).where(Station.code == "PC-07"))
    play = db.scalar(select(PlaySession).where(PlaySession.station_id == station.id, PlaySession.status == "ACTIVE"))
    assert started.status_code == 200, started.text
    assert started.json()["desired"] == "UNLOCK"
    assert locked.status_code == 200, locked.text
    assert locked.json()["player_locked"] is True
    assert locked.json()["player_logged_in"] is True
    assert locked.json()["desired"] == "LOCK"
    assert locked.json()["holder_name"] == "Lock Player"
    assert locked.json()["holder_username"] == "play.lock"
    assert still_in.json()["player_locked"] is True
    assert still_in.json()["remaining_seconds"] > 0
    assert launch.status_code == 409
    assert stolen.status_code == 409
    assert unlocked.status_code == 200, unlocked.text
    assert unlocked.json()["player_locked"] is False
    assert unlocked.json()["player_logged_in"] is True
    assert unlocked.json()["desired"] == "UNLOCK"
    assert beat.json()["desired"] == "UNLOCK"
    assert play is not None
    assert play.player_locked is False
    assert play.player_logged_in_at is not None
