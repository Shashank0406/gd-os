from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.enums import BillingMode, PaymentMethod
from app.services.access import create_user
from app.services.customers import register_customer
from app.services.sessions import end_session, start_session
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
        billing_mode=BillingMode.POSTPAID,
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
            json={"station_code": "PC-11", "billing_mode": "POSTPAID", "guest_label": "Nope"},
        )
    finally:
        app.dependency_overrides.clear()

    assert signed_in.status_code == 200
    assert mine.status_code == 200, mine.text
    body = mine.json()
    assert body["station_code"] == "PC-12"
    assert body["billing_mode"] == "POSTPAID"
    assert body["hourly_rate_rupees"] == "150.00"
    assert body["remaining_seconds"] is None
    assert body["balance_rupees"] == "2.50"
    assert active.status_code == 401
    assert other_mine.status_code == 404
    assert start_denied.status_code == 401
    assert other.id is not None

    with staff_client(db, "CASHIER", "play-till") as till:
        staff_mine = till.get("/sessions/mine")
    assert staff_mine.status_code == 401

    end_session(db, session_id=str(play.id), staff=staff, payment_method=PaymentMethod.CASH, now=datetime.now(timezone.utc))
    app.dependency_overrides[get_db] = override_db
    try:
        after = client.get("/sessions/mine", headers=headers)
    finally:
        app.dependency_overrides.clear()
    assert after.status_code == 404
