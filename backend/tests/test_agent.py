from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.enums import BillingMode, PaymentMethod
from app.services.access import create_user
from app.services.sessions import end_session, player_login, start_session
from app.models.station import Station
from sqlalchemy import select
from tests.players import make_player
from tests.staff_client import TEST_PASSWORD, staff_client

MAC = "aa:bb:cc:dd:ee:01"
OTHER_MAC = "AA-BB-CC-DD-EE-02"
HARDWARE = "11111111-1111-4111-8111-111111111111"
OTHER_HARDWARE = "22222222-2222-4222-8222-222222222222"
START = datetime(2026, 11, 22, 4, 0, tzinfo=timezone.utc)


def test_unpaired_pc_is_locked_out_and_a_session_unlocks_it(db) -> None:
    seed(db)
    with staff_client(db, "MANAGER", "agent-manager") as client:
        missing = client.post("/agent/heartbeat", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        assert missing.status_code == 404

        paired = client.post(
            "/stations/PC-01/agent",
            json={"mac_address": "AA-BB-CC-DD-EE-01", "hardware_uuid": HARDWARE.upper()},
        )
        assert paired.status_code == 201, paired.text
        assert paired.json()["mac_address"] == MAC

        locked = client.post("/agent/heartbeat", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        assert locked.status_code == 200, locked.text
        assert locked.json()["station_code"] == "PC-01"
        assert locked.json()["desired"] == "LOCK"
        assert locked.json()["session_id"] is None

        cashier = create_user(
            db,
            username="agent-cashier",
            password=TEST_PASSWORD,
            display_name="Desk",
            role_name="CASHIER",
            actor=None,
        )
        player = make_player(db, "agent.guest", "9876500201")
        moment = datetime.now(timezone.utc)
        play = start_session(
            db,
            station_code="PC-01",
            staff=cashier,
            billing_mode=BillingMode.ACCOUNT_TIME,
            customer_id=str(player.id),
            now=moment,
        )
        waiting = client.post("/agent/heartbeat", json={"mac_address": MAC, "hardware_uuid": HARDWARE, "desired": "LOCK"})
        assert waiting.status_code == 200, waiting.text
        assert waiting.json()["desired"] == "LOCK"
        from app.services.time_ledger import recharge

        recharge(db, customer_id=str(player.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH, now=moment)
        station = db.scalar(select(Station).where(Station.code == "PC-01"))
        player_login(db, customer=player, station=station, now=moment)
        unlocked = client.post("/agent/heartbeat", json={"mac_address": MAC, "hardware_uuid": HARDWARE, "desired": "LOCK"})
        assert unlocked.status_code == 200, unlocked.text
        assert unlocked.json()["desired"] == "UNLOCK"
        assert unlocked.json()["session_id"] == str(play.id)

        end_session(db, session_id=str(play.id), staff=cashier, now=moment + timedelta(minutes=1))
        locked_again = client.post("/agent/heartbeat", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        assert locked_again.json()["desired"] == "LOCK"

        floor = client.get("/stations")
        pc = next(item for item in floor.json() if item["code"] == "PC-01")
        assert pc["agent_desired"] == "LOCK"
        assert pc["mac_address"] == MAC
        assert pc["hardware_uuid"] == HARDWARE
        assert pc["last_heartbeat_at"] is not None
        ps5 = next(item for item in floor.json() if item["code"] == "PS5-01")
        assert ps5["agent_desired"] is None
        assert ps5["mac_address"] is None


def test_cashier_cannot_pair_and_other_devices_cannot_run_an_agent(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "agent-desk") as client:
        denied = client.post("/stations/PC-02/agent", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        assert denied.status_code == 403
    with staff_client(db, "MANAGER", "agent-manager-2") as client:
        rejected = client.post("/stations/PS5-01/agent", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        assert rejected.status_code == 422
        cashier = client.post("/stations/CASHIER-01/agent", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        assert cashier.status_code == 422


def test_mac_and_hardware_must_stay_a_pair(db) -> None:
    seed(db)
    with staff_client(db, "MANAGER", "agent-manager-3") as client:
        first = client.post("/stations/PC-03/agent", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        assert first.status_code == 201, first.text
        second = client.post("/stations/PC-04/agent", json={"mac_address": OTHER_MAC, "hardware_uuid": OTHER_HARDWARE})
        assert second.status_code == 201, second.text
        stolen = client.post("/stations/PC-05/agent", json={"mac_address": MAC, "hardware_uuid": OTHER_HARDWARE})
        assert stolen.status_code == 409
        mismatch = client.post("/agent/heartbeat", json={"mac_address": MAC, "hardware_uuid": OTHER_HARDWARE})
        assert mismatch.status_code == 409
        unknown = client.post(
            "/agent/heartbeat",
            json={"mac_address": "aa:bb:cc:dd:ee:99", "hardware_uuid": "33333333-3333-4333-8333-333333333333"},
        )
        assert unknown.status_code == 404


def test_customer_token_cannot_pair_a_pc(db) -> None:
    seed(db)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    try:
        registered = client.post(
            "/customers/register",
            json={
                "username": "no.agent",
                "password": "player-pass-1",
                "display_name": "No Agent",
                "mobile": "9876522222",
            },
        )
        token = registered.json()["access_token"]
        denied = client.post(
            "/stations/PC-06/agent",
            headers={"Authorization": f"Bearer {token}"},
            json={"mac_address": MAC, "hardware_uuid": HARDWARE},
        )
    finally:
        app.dependency_overrides.clear()
    assert denied.status_code == 401


LOCK_MAC = "aa:bb:cc:dd:ee:41"
LOCK_HARDWARE = "44444444-4444-4444-8444-444444444444"


def test_floor_lock_covers_the_pc_without_pausing(db) -> None:
    seed(db)
    with staff_client(db, "MANAGER", "lock-pair") as client:
        paired = client.post(
            "/stations/PC-08/agent",
            json={"mac_address": LOCK_MAC, "hardware_uuid": LOCK_HARDWARE},
        )
        cover = make_player(db, "agent.cover", "9876500202", "Cover")
        client.post(f"/customers/{cover.id}/time", json={"product_code": "PC-1H", "payment_method": "CASH"})
        started = client.post(
            "/sessions",
            json={"station_code": "PC-08", "billing_mode": "ACCOUNT_TIME", "customer_id": str(cover.id)},
        )
        station = db.scalar(select(Station).where(Station.code == "PC-08"))
        player_login(db, customer=cover, station=station)
        body = {"mac_address": LOCK_MAC, "hardware_uuid": LOCK_HARDWARE}
        open_beat = client.post("/agent/heartbeat", json=body)
        locked = client.post(f"/sessions/{started.json()['id']}/lock")
        locked_beat = client.post("/agent/heartbeat", json=body)
        play = client.post("/agent/play", json=body)
        client.post(f"/sessions/{started.json()['id']}/unlock")
        unlocked_beat = client.post("/agent/heartbeat", json=body)
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={})
    assert paired.status_code == 201, paired.text
    assert started.status_code == 201, started.text
    assert open_beat.json()["desired"] == "UNLOCK"
    assert locked.status_code == 200, locked.text
    assert locked_beat.json()["desired"] == "LOCK"
    assert play.json()["desired"] == "LOCK"
    assert play.json()["screen_locked"] is True
    assert play.json()["paused"] is False
    assert play.json()["holder_name"] == "Cover"
    assert unlocked_beat.json()["desired"] == "UNLOCK"
    assert ended.status_code == 200, ended.text


LAUNCH_MAC = "aa:bb:cc:dd:ee:51"
LAUNCH_HARDWARE = "55555555-5555-4555-8555-555555555555"


def test_heartbeat_names_the_app_the_player_started(db) -> None:
    seed(db)
    player = make_player(db, "agent.launch", "9876500203", "Launcher")
    with staff_client(db, "MANAGER", "launch-pair") as client:
        paired = client.post(
            "/stations/PC-03/agent",
            json={"mac_address": LAUNCH_MAC, "hardware_uuid": LAUNCH_HARDWARE},
        )
        client.post(f"/customers/{player.id}/time", json={"product_code": "PC-1H", "payment_method": "CASH"})
        started = client.post(
            "/sessions",
            json={"station_code": "PC-03", "billing_mode": "ACCOUNT_TIME", "customer_id": str(player.id)},
        )
    assert paired.status_code == 201, paired.text
    station = db.scalar(select(Station).where(Station.code == "PC-03"))
    player_login(db, customer=player, station=station)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    probe = TestClient(app)
    try:
        signed_in = probe.post("/customers/login", json={"username": "agent.launch", "password": TEST_PASSWORD})
        token = signed_in.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        body = {"mac_address": LAUNCH_MAC, "hardware_uuid": LAUNCH_HARDWARE}
        waiting = probe.post("/agent/heartbeat", json=body)
        steam = probe.post("/agent/play/launch", headers=headers, json={**body, "app": "steam"})
        beat = probe.post("/agent/heartbeat", json=body)
        again = probe.post("/agent/play/launch", headers=headers, json={**body, "app": "discord"})
        next_beat = probe.post("/agent/heartbeat", json=body)
    finally:
        app.dependency_overrides.clear()
    with staff_client(db, "CASHIER", "launch-lock") as till:
        locked = till.post(f"/sessions/{started.json()['id']}/lock")
        covered = till.post("/agent/heartbeat", json={"mac_address": LAUNCH_MAC, "hardware_uuid": LAUNCH_HARDWARE})
        till.post(f"/sessions/{started.json()['id']}/end", json={})
    assert waiting.json()["launch"] is None
    assert waiting.json()["launch_seq"] == 0
    assert steam.status_code == 200, steam.text
    assert steam.json()["launched_app"] == "steam"
    assert beat.json()["desired"] == "UNLOCK"
    assert beat.json()["launch"] == "steam"
    assert beat.json()["launch_uri"] == "steam://open/games"
    assert beat.json()["launch_seq"] == 1
    assert again.status_code == 200, again.text
    assert next_beat.json()["launch"] == "discord"
    assert next_beat.json()["launch_seq"] == 2
    assert locked.status_code == 200, locked.text
    assert covered.json()["desired"] == "LOCK"
    assert covered.json()["launch"] is None
