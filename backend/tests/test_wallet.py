from decimal import Decimal

from app.db.seed import seed
from app.services.customers import register_customer
from tests.staff_client import TEST_PASSWORD, staff_client


def test_wallet_top_up_is_takings_and_session_spend_is_not(db) -> None:
    seed(db)
    customer = register_customer(
        db,
        username="wallet.one",
        password=TEST_PASSWORD,
        display_name="Wallet One",
        mobile="9000077777",
    )
    with staff_client(db, "CASHIER", "wallet-desk") as client:
        empty = client.post(
            f"/customers/{customer.id}/wallet",
            json={"amount_rupees": "0.00", "payment_method": "CASH"},
        )
        topped = client.post(
            f"/customers/{customer.id}/wallet",
            json={"amount_rupees": "100.00", "payment_method": "CASH"},
        )
        found = client.get("/customers/search", params={"q": "Wallet One"})
        started = client.post(
            "/sessions",
            json={
                "station_code": "PC-10",
                "billing_mode": "PREPAID",
                "customer_id": str(customer.id),
                "duration_seconds": 60,
                "payment_method": "WALLET",
            },
        )
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": None})
        after = client.get("/customers/search", params={"q": "Wallet One"})
        takings = client.get("/reports/takings")
        guest = client.post(
            "/sessions",
            json={
                "station_code": "PC-11",
                "billing_mode": "PREPAID",
                "guest_label": "No wallet",
                "duration_seconds": 60,
                "payment_method": "WALLET",
            },
        )
    assert empty.status_code == 422
    assert topped.status_code == 200, topped.text
    assert topped.json()["wallet_balance_rupees"] == "100.00"
    assert found.json()[0]["wallet_balance_rupees"] == "100.00"
    assert started.status_code == 201, started.text
    assert started.json()["amount_paid_rupees"] == "2.50"
    assert started.json()["wallet_balance_rupees"] == "97.50"
    assert ended.status_code == 200, ended.text
    assert ended.json()["final_amount_rupees"] == "2.50"
    assert after.json()[0]["wallet_balance_rupees"] == "97.50"
    body = takings.json()
    wallet_lines = [item for item in body["payments"] if item["station_code"] == "WALLET"]
    assert wallet_lines
    assert wallet_lines[0]["amount_rupees"] == "100.00"
    assert wallet_lines[0]["method"] == "CASH"
    assert Decimal(body["total_rupees"]) >= Decimal("100.00")
    session_wallet = [item for item in body["payments"] if item["method"] == "WALLET"]
    assert session_wallet == []
    assert guest.status_code == 422


def test_wallet_refuses_when_the_balance_is_too_small(db) -> None:
    seed(db)
    customer = register_customer(
        db,
        username="wallet.poor",
        password=TEST_PASSWORD,
        display_name="Wallet Poor",
        mobile="9000088888",
    )
    with staff_client(db, "CASHIER", "wallet-poor") as client:
        started = client.post(
            "/sessions",
            json={
                "station_code": "PC-12",
                "billing_mode": "PREPAID",
                "customer_id": str(customer.id),
                "duration_seconds": 60,
                "payment_method": "WALLET",
            },
        )
    assert started.status_code == 409
