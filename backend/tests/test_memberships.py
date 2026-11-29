from decimal import Decimal

from app.db.seed import seed
from app.services.customers import register_customer
from tests.staff_client import TEST_PASSWORD, staff_client


def test_a_member_pc_session_uses_the_saved_member_rate(db) -> None:
    seed(db)
    customer = register_customer(
        db,
        username="member.one",
        password=TEST_PASSWORD,
        display_name="Member One",
        mobile="9000011111",
    )
    with staff_client(db, "CASHIER", "member-desk") as client:
        plans = client.get("/memberships")
        sold = client.post(
            f"/customers/{customer.id}/memberships",
            json={"plan_code": "MEMBER", "payment_method": "CASH"},
        )
        again = client.post(
            f"/customers/{customer.id}/memberships",
            json={"plan_code": "MEMBER", "payment_method": "CASH"},
        )
        found = client.get("/customers/search", params={"q": "Member One"})
    assert plans.status_code == 200, plans.text
    member = next(item for item in plans.json() if item["code"] == "MEMBER")
    assert member["price_rupees"] == "999.00"
    assert member["pc_hourly_rate_rupees"] == "120.00"
    assert sold.status_code == 201, sold.text
    assert sold.json()["plan_code"] == "MEMBER"
    assert again.status_code == 409
    row = found.json()[0]
    assert row["membership_name"] == "Member"
    assert row["membership_pc_hourly_rate_rupees"] == "120.00"

    with staff_client(db, "CASHIER", "member-play") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-04", "billing_mode": "POSTPAID", "customer_id": str(customer.id)},
        )
        assert started.status_code == 201, started.text
        assert started.json()["hourly_rate_rupees"] == "120.00"
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": "CASH"})
    assert ended.status_code == 200, ended.text
    assert ended.json()["final_amount_rupees"] == "2.00"


def test_guest_play_keeps_the_cafe_pc_rate(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "guest-rate") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-05", "billing_mode": "POSTPAID", "guest_label": "Not a member"},
        )
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": "CASH"})
    assert started.json()["hourly_rate_rupees"] == "150.00"
    assert ended.json()["final_amount_rupees"] == "2.50"


def test_membership_sale_is_in_takings_and_cashier_cannot_change_the_plan(db) -> None:
    seed(db)
    customer = register_customer(
        db,
        username="member.two",
        password=TEST_PASSWORD,
        display_name="Member Two",
        mobile="9000022222",
    )
    with staff_client(db, "CASHIER", "member-takings") as client:
        plans = client.get("/memberships")
        plan_id = next(item["id"] for item in plans.json() if item["code"] == "MEMBER")
        denied = client.patch(f"/memberships/{plan_id}", json={"price_rupees": "1.00"})
        sold = client.post(
            f"/customers/{customer.id}/memberships",
            json={"plan_code": "MEMBER", "payment_method": "UPI"},
        )
        takings = client.get("/reports/takings")
    assert denied.status_code == 403
    assert sold.status_code == 201, sold.text
    body = takings.json()
    member_lines = [item for item in body["payments"] if item["station_code"] == "MEMBER"]
    assert member_lines
    assert member_lines[0]["amount_rupees"] == "999.00"
    assert member_lines[0]["method"] == "UPI"
    upi = next(item for item in body["by_method"] if item["method"] == "UPI")
    assert Decimal(upi["amount_rupees"]) >= Decimal("999.00")


def test_an_open_session_keeps_its_rate_after_membership_is_sold(db) -> None:
    seed(db)
    customer = register_customer(
        db,
        username="member.late",
        password=TEST_PASSWORD,
        display_name="Late Member",
        mobile="9000033333",
    )
    with staff_client(db, "CASHIER", "late-member") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-06", "billing_mode": "POSTPAID", "customer_id": str(customer.id)},
        )
        client.post(
            f"/customers/{customer.id}/memberships",
            json={"plan_code": "MEMBER", "payment_method": "CASH"},
        )
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": "CASH"})
    assert started.json()["hourly_rate_rupees"] == "150.00"
    assert ended.json()["final_amount_rupees"] == "2.50"
