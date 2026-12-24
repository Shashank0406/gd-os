from app.db.seed import seed
from tests.players import make_player
from tests.staff_client import staff_client


def test_counter_snack_sale_counts_in_takings(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "pos-desk") as client:
        items = client.get("/pos/items")
        sold = client.post("/pos/sales", json={"item_code": "COLA", "quantity": 2, "payment_method": "UPI"})
        takings = client.get("/reports/takings")
        hidden = client.post(
            "/pos/items",
            json={"code": "SODA", "name": "Soda", "category": "DRINK", "price_rupees": "35.00"},
        )
    assert items.status_code == 200, items.text
    codes = {row["code"] for row in items.json()}
    assert {"WATER", "COLA", "TEA", "CHIPS"} <= codes
    assert sold.status_code == 201, sold.text
    assert sold.json()["amount_rupees"] == "80.00"
    assert sold.json()["session_id"] is None
    assert takings.json()["total_rupees"] == "80.00"
    assert any(row["station_code"] == "POS" for row in takings.json()["payments"])
    assert hidden.status_code == 403


def test_session_snack_can_use_wallet_and_does_not_change_play_bill(db) -> None:
    seed(db)
    player = make_player(db)
    with staff_client(db, "CASHIER", "pos-wallet-desk") as client:
        topped = client.post(
            f"/customers/{player.id}/wallet",
            json={"amount_rupees": "100.00", "payment_method": "CASH"},
        )
        started = client.post(
            "/sessions",
            json={"station_code": "PC-08", "billing_mode": "ACCOUNT_TIME", "customer_id": str(player.id)},
        )
        sold = client.post(
            "/pos/sales",
            json={
                "item_code": "CHIPS",
                "quantity": 1,
                "payment_method": "WALLET",
                "session_id": started.json()["id"],
            },
        )
        due = client.get(f"/sessions/{started.json()['id']}/due")
        takings = client.get("/reports/takings")
        wallet = client.get("/customers/search", params={"q": player.display_name})
    assert topped.status_code == 200, topped.text
    assert started.status_code == 201, started.text
    assert sold.status_code == 201, sold.text
    assert sold.json()["session_id"] == started.json()["id"]
    assert sold.json()["customer_id"] == str(player.id)
    assert sold.json()["amount_rupees"] == "30.00"
    assert due.status_code == 200, due.text
    assert due.json()["balance_rupees"] == "0.00"
    assert takings.json()["total_rupees"] == "100.00"
    assert wallet.json()[0]["wallet_balance_rupees"] == "70.00"


def test_manager_day_report_lists_snack_revenue(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "pos-report-desk") as client:
        sold = client.post("/pos/sales", json={"item_code": "WATER", "quantity": 1, "payment_method": "CASH"})
    with staff_client(db, "MANAGER", "pos-report-manager") as manager:
        report = manager.get("/reports/day")
    assert sold.status_code == 201, sold.text
    packs = {row["code"]: row for row in report.json()["revenue_by_package"]}
    assert packs["WATER"]["kind"] == "POS"
    assert packs["WATER"]["amount_rupees"] == "20.00"
