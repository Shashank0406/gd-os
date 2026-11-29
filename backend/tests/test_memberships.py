from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.db.seed import seed
from app.models.enums import BillingMode, PaymentMethod
from app.services.access import create_user
from app.services.customers import register_customer
from app.models.membership import CustomerMembership
from app.services.memberships import sell_membership
from app.services.sessions import end_session, start_session
from tests.staff_client import TEST_PASSWORD, staff_client

START = datetime(2026, 11, 29, 10, 0, tzinfo=timezone.utc)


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
        found = client.get("/customers/search", params={"q": "Member One"})
    assert plans.status_code == 200, plans.text
    member = next(item for item in plans.json() if item["code"] == "MEMBER")
    assert member["price_rupees"] == "999.00"
    assert member["pc_hourly_rate_rupees"] == "120.00"
    assert member["ps5_hourly_rate_rupees"] == "200.00"
    assert member["sim_hourly_rate_rupees"] == "640.00"
    assert sold.status_code == 201, sold.text
    assert sold.json()["plan_code"] == "MEMBER"
    assert sold.json()["ps5_hourly_rate_rupees"] == "200.00"
    assert sold.json()["sim_hourly_rate_rupees"] == "640.00"
    row = found.json()[0]
    assert row["membership_name"] == "Member"
    assert row["membership_pc_hourly_rate_rupees"] == "120.00"
    assert row["membership_ps5_hourly_rate_rupees"] == "200.00"
    assert row["membership_sim_hourly_rate_rupees"] == "640.00"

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


def test_a_member_ps5_and_sim_session_use_the_saved_member_rates(db) -> None:
    seed(db)
    customer = register_customer(
        db,
        username="member.console",
        password=TEST_PASSWORD,
        display_name="Member Console",
        mobile="9000077777",
    )
    with staff_client(db, "CASHIER", "member-console") as client:
        client.post(
            f"/customers/{customer.id}/memberships",
            json={"plan_code": "MEMBER", "payment_method": "CASH"},
        )
        ps5 = client.post(
            "/sessions",
            json={"station_code": "PS5-01", "billing_mode": "POSTPAID", "customer_id": str(customer.id)},
        )
        ps5_end = client.post(f"/sessions/{ps5.json()['id']}/end", json={"payment_method": "CASH"})
        sim = client.post(
            "/sessions",
            json={"station_code": "SIM-01", "billing_mode": "POSTPAID", "customer_id": str(customer.id)},
        )
        sim_end = client.post(f"/sessions/{sim.json()['id']}/end", json={"payment_method": "CASH"})
        guest_ps5 = client.post(
            "/sessions",
            json={"station_code": "PS5-02", "billing_mode": "POSTPAID", "guest_label": "Walk-in PS5"},
        )
        guest_ps5_end = client.post(f"/sessions/{guest_ps5.json()['id']}/end", json={"payment_method": "CASH"})
        guest_sim = client.post(
            "/sessions",
            json={"station_code": "SIM-02", "billing_mode": "POSTPAID", "guest_label": "Walk-in sim"},
        )
        guest_sim_end = client.post(f"/sessions/{guest_sim.json()['id']}/end", json={"payment_method": "CASH"})
    assert ps5.json()["hourly_rate_rupees"] == "200.00"
    assert ps5_end.json()["final_amount_rupees"] == "3.33"
    assert sim.json()["hourly_rate_rupees"] == "640.00"
    assert sim_end.json()["final_amount_rupees"] == "10.67"
    assert guest_ps5.json()["hourly_rate_rupees"] == "250.00"
    assert guest_ps5_end.json()["final_amount_rupees"] == "4.17"
    assert guest_sim.json()["hourly_rate_rupees"] == "800.00"
    assert guest_sim_end.json()["final_amount_rupees"] == "13.33"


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


def test_renewing_a_membership_extends_from_the_current_end(db) -> None:
    seed(db)
    customer = register_customer(
        db,
        username="member.renew",
        password=TEST_PASSWORD,
        display_name="Renew One",
        mobile="9000044444",
    )
    with staff_client(db, "CASHIER", "member-renew") as client:
        first = client.post(
            f"/customers/{customer.id}/memberships",
            json={"plan_code": "MEMBER", "payment_method": "CASH"},
        )
        second = client.post(
            f"/customers/{customer.id}/memberships",
            json={"plan_code": "MEMBER", "payment_method": "UPI"},
        )
        found = client.get("/customers/search", params={"q": "Renew One"})
        takings = client.get("/reports/takings")
        started = client.post(
            "/sessions",
            json={"station_code": "PC-07", "billing_mode": "POSTPAID", "customer_id": str(customer.id)},
        )
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": "CASH"})
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert second.json()["starts_at_utc"] == first.json()["ends_at_utc"]
    row = found.json()[0]
    assert row["membership_name"] == "Member"
    assert row["membership_ends_at_utc"] == second.json()["ends_at_utc"]
    assert row["membership_pc_hourly_rate_rupees"] == "120.00"
    member_lines = [item for item in takings.json()["payments"] if item["station_code"] == "MEMBER"]
    assert [item["amount_rupees"] for item in member_lines] == ["999.00", "999.00"]
    assert started.json()["hourly_rate_rupees"] == "120.00"
    assert ended.json()["final_amount_rupees"] == "2.00"


def test_an_expired_membership_starts_again_from_now(db) -> None:
    seed(db)
    customer = register_customer(
        db,
        username="member.expired",
        password=TEST_PASSWORD,
        display_name="Expired One",
        mobile="9000055555",
    )
    cashier = create_user(
        db,
        username="member-gap",
        password=TEST_PASSWORD,
        display_name="Gap desk",
        role_name="CASHIER",
        actor=None,
    )
    first = sell_membership(
        db,
        customer_id=str(customer.id),
        staff=cashier,
        plan_code="MEMBER",
        payment_method=PaymentMethod.CASH,
        now=START,
    )
    later = START + timedelta(days=31)
    second = sell_membership(
        db,
        customer_id=str(customer.id),
        staff=cashier,
        plan_code="MEMBER",
        payment_method=PaymentMethod.CASH,
        now=later,
    )
    play = start_session(
        db,
        station_code="PC-08",
        staff=cashier,
        billing_mode=BillingMode.POSTPAID,
        customer_id=str(customer.id),
        now=later,
    )
    ended = end_session(
        db,
        session_id=str(play.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=later + timedelta(minutes=1),
    )
    assert first.ends_at < later
    assert second.starts_at == later
    assert play.hourly_rate_rupees == Decimal("120.00")
    assert ended.final_amount_rupees == Decimal("2.00")


def test_a_plan_change_applies_to_new_membership_sales_only(db) -> None:
    seed(db)
    customer = register_customer(
        db,
        username="member.plan",
        password=TEST_PASSWORD,
        display_name="Plan Change",
        mobile="9000066666",
    )
    with staff_client(db, "CASHIER", "member-old-sale") as client:
        plans = client.get("/memberships")
        first = client.post(
            f"/customers/{customer.id}/memberships",
            json={"plan_code": "MEMBER", "payment_method": "CASH"},
        )
    plan_id = next(item["id"] for item in plans.json() if item["code"] == "MEMBER")
    assert first.json()["price_rupees"] == "999.00"
    assert first.json()["pc_hourly_rate_rupees"] == "120.00"

    with staff_client(db, "MANAGER", "member-manager") as client:
        denied = client.patch(
            f"/memberships/{plan_id}",
            json={"price_rupees": "888.00", "pc_hourly_rate_rupees": "100.00", "duration_days": 15},
        )
    assert denied.status_code == 403

    with staff_client(db, "SUPER_ADMIN", "member-admin") as client:
        bad = client.patch(f"/memberships/{plan_id}", json={"duration_days": 0})
        changed = client.patch(
            f"/memberships/{plan_id}",
            json={
                "price_rupees": "888.00",
                "pc_hourly_rate_rupees": "100.00",
                "ps5_hourly_rate_rupees": "180.00",
                "sim_hourly_rate_rupees": "720.00",
                "duration_days": 15,
            },
        )
        audit = client.get("/audit")
    assert bad.status_code == 422
    assert changed.status_code == 200, changed.text
    assert changed.json()["price_rupees"] == "888.00"
    assert changed.json()["pc_hourly_rate_rupees"] == "100.00"
    assert changed.json()["ps5_hourly_rate_rupees"] == "180.00"
    assert changed.json()["sim_hourly_rate_rupees"] == "720.00"
    assert changed.json()["duration_days"] == 15
    assert "membership.plan_changed" in [item["action"] for item in audit.json()]

    with staff_client(db, "CASHIER", "member-new-sale") as client:
        second = client.post(
            f"/customers/{customer.id}/memberships",
            json={"plan_code": "MEMBER", "payment_method": "CASH"},
        )
        started = client.post(
            "/sessions",
            json={"station_code": "PC-09", "billing_mode": "POSTPAID", "customer_id": str(customer.id)},
        )
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": "CASH"})
    assert second.status_code == 201, second.text
    assert second.json()["price_rupees"] == "888.00"
    assert second.json()["pc_hourly_rate_rupees"] == "100.00"
    assert datetime.fromisoformat(second.json()["ends_at_utc"]) - datetime.fromisoformat(second.json()["starts_at_utc"]) == timedelta(
        days=15
    )
    assert started.json()["hourly_rate_rupees"] == "120.00"
    assert ended.json()["final_amount_rupees"] == "2.00"
    kept = db.get(CustomerMembership, first.json()["id"])
    assert kept is not None
    assert kept.price_rupees == Decimal("999.00")
    assert kept.pc_hourly_rate_rupees == Decimal("120.00")
    assert kept.ps5_hourly_rate_rupees == Decimal("200.00")
    assert kept.sim_hourly_rate_rupees == Decimal("640.00")
