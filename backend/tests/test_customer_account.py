from fastapi.testclient import TestClient

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.enums import PaymentMethod
from app.services.access import create_user
from app.services.customers import register_customer
from app.services.time_ledger import recharge
from app.services.wallet import top_up
from tests.staff_client import TEST_PASSWORD

PLAYER_PASSWORD = "player-pass-1"


def _client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


def test_player_can_manage_account_details_time_and_orders(db) -> None:
    seed(db)
    player = register_customer(
        db,
        username="acct.player",
        password=PLAYER_PASSWORD,
        display_name="Account Player",
        mobile="9876500841",
        email="acct.player@example.test",
    )
    cashier = create_user(
        db,
        username="acct-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    recharge(db, customer_id=str(player.id), staff=cashier, product_code="PC-1H", payment_method=PaymentMethod.CASH)
    top_up(db, customer_id=str(player.id), staff=cashier, amount_rupees="50.00", payment_method=PaymentMethod.CASH)
    client = _client(db)
    try:
        token = client.post("/customers/login", json={"username": "acct.player", "password": PLAYER_PASSWORD}).json()[
            "access_token"
        ]
        headers = {"Authorization": f"Bearer {token}"}
        me = client.get("/customers/me", headers=headers)
        renamed = client.patch(
            "/customers/me",
            headers=headers,
            json={"display_name": "Cafe Regular", "mobile": "9876500841", "email": "acct.player@example.test"},
        )
        bad_password = client.post(
            "/customers/me/password",
            headers=headers,
            json={"current_password": "wrong-pass", "new_password": "player-pass-2"},
        )
        changed = client.post(
            "/customers/me/password",
            headers=headers,
            json={"current_password": PLAYER_PASSWORD, "new_password": "player-pass-2"},
        )
        old_login = client.post("/customers/login", json={"username": "acct.player", "password": PLAYER_PASSWORD})
        new_login = client.post("/customers/login", json={"username": "acct.player", "password": "player-pass-2"})
        time_wallet = client.get("/customers/me/time", headers=headers)
        orders = client.get("/customers/me/orders", headers=headers)
    finally:
        app.dependency_overrides.clear()

    assert me.status_code == 200, me.text
    assert me.json()["username"] == "acct.player"
    assert me.json()["created_at_utc"]
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["display_name"] == "Cafe Regular"
    assert bad_password.status_code == 401
    assert changed.status_code == 200, changed.text
    assert old_login.status_code == 401
    assert new_login.status_code == 200, new_login.text
    assert time_wallet.status_code == 200, time_wallet.text
    assert time_wallet.json()["remaining_seconds"] > 0
    assert time_wallet.json()["active"][0]["product_code"] == "PC-1H"
    kinds = {row["kind"] for row in orders.json()}
    assert "TIME" in kinds
    assert "TOPUP" in kinds


def test_player_can_link_google_to_the_signed_in_account(db, monkeypatch) -> None:
    from app.services import google_auth

    seed(db)
    register_customer(
        db,
        username="acct.google",
        password=PLAYER_PASSWORD,
        display_name="Google Link",
        mobile="9876500842",
        email="acct.google@example.test",
    )
    monkeypatch.setattr(
        google_auth,
        "verify_google_id_token",
        lambda _token: {"sub": "google-sub-acct", "email": "acct.google@example.test", "name": "Google Link"},
    )
    monkeypatch.setattr("app.api.customers.verify_google_id_token", google_auth.verify_google_id_token)
    client = _client(db)
    try:
        token = client.post("/customers/login", json={"username": "acct.google", "password": PLAYER_PASSWORD}).json()[
            "access_token"
        ]
        headers = {"Authorization": f"Bearer {token}"}
        linked = client.post("/customers/me/google", headers=headers, json={"id_token": "x" * 24})
        mismatch = client.post("/customers/me/google", headers=headers, json={"id_token": "x" * 24})
    finally:
        app.dependency_overrides.clear()
    assert linked.status_code == 200, linked.text
    assert linked.json()["has_google"] is True
    assert mismatch.status_code == 200, mismatch.text
