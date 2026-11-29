from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.station import Station
from app.services.sessions import player_login, start_session
from sqlalchemy import select
from tests.players import make_player
from tests.staff_client import TEST_PASSWORD, staff_client

MAC = "aa:bb:cc:dd:ee:44"
HARDWARE = "44444444-4444-4444-8444-444444444444"


def test_play_home_lists_cafe_apps_and_can_launch_cs2(db) -> None:
    seed(db)
    player = make_player(db, "apps.cs2", "9876500444")
    with staff_client(db, "MANAGER", "apps-pair") as client:
        catalog = client.get("/agent/apps")
        paired = client.post("/stations/PC-04/agent", json={"mac_address": MAC, "hardware_uuid": HARDWARE})
        client.post(f"/customers/{player.id}/time", json={"product_code": "PC-1H", "payment_method": "CASH"})
        started = client.post(
            "/sessions",
            json={"station_code": "PC-04", "billing_mode": "ACCOUNT_TIME", "customer_id": str(player.id)},
        )
    assert catalog.status_code == 200, catalog.text
    codes = {item["code"] for item in catalog.json()}
    assert {"steam", "epic", "cs2", "dota2", "games"} <= codes
    assert paired.status_code == 201, paired.text
    assert started.status_code == 201, started.text
    station = db.scalar(select(Station).where(Station.code == "PC-04"))
    player_login(db, customer=player, station=station, now=datetime.now(timezone.utc))

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    probe = TestClient(app)
    try:
        token = probe.post("/customers/login", json={"username": "apps.cs2", "password": TEST_PASSWORD}).json()[
            "access_token"
        ]
        headers = {"Authorization": f"Bearer {token}"}
        body = {"mac_address": MAC, "hardware_uuid": HARDWARE}
        missing = probe.post("/agent/play/launch", headers=headers, json={**body, "app": "notepad"})
        cs2 = probe.post("/agent/play/launch", headers=headers, json={**body, "app": "cs2"})
        beat = probe.post("/agent/heartbeat", json=body)
    finally:
        app.dependency_overrides.clear()
    with staff_client(db, "CASHIER", "apps-end") as till:
        till.post(f"/sessions/{started.json()['id']}/end", json={})

    assert missing.status_code == 422
    assert cs2.status_code == 200, cs2.text
    assert cs2.json()["launched_app"] == "cs2"
    assert beat.json()["launch"] == "cs2"
    assert beat.json()["launch_uri"] == "steam://rungameid/730"


def test_office_adds_and_hides_a_play_tile(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "apps-cashier") as till:
        blocked = till.post(
            "/play-apps",
            json={
                "code": "pubg",
                "name": "PUBG",
                "group": "games",
                "blurb": "Battle royale",
                "launch_uri": "steam://rungameid/578080",
            },
        )
    assert blocked.status_code == 403

    with staff_client(db, "SUPER_ADMIN", "apps-office") as office:
        listed = office.get("/play-apps")
        created = office.post(
            "/play-apps",
            json={
                "code": "pubg",
                "name": "PUBG",
                "group": "games",
                "blurb": "Battle royale",
                "launch_uri": "steam://rungameid/578080",
            },
        )
        hidden = office.patch(f"/play-apps/{created.json()['id']}", json={"is_active": False})
        public = office.get("/agent/apps")
        staff = office.get("/play-apps")
    assert listed.status_code == 200, listed.text
    assert created.status_code == 201, created.text
    assert created.json()["code"] == "pubg"
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["is_active"] is False
    public_codes = {item["code"] for item in public.json()}
    staff_codes = {item["code"] for item in staff.json()}
    assert "pubg" not in public_codes
    assert "pubg" in staff_codes
    assert "steam" in public_codes
