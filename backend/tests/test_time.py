from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.db.seed import seed
from app.models.enums import BillingMode, PaymentMethod
from app.services.access import create_user
from app.services.customers import register_customer
from app.services.sessions import SessionError, end_session, player_login, start_session
from app.services.time_ledger import recharge, remaining_seconds
from app.models.station import Station
from sqlalchemy import select
from tests.staff_client import TEST_PASSWORD, staff_client

START = datetime(2026, 11, 29, 10, 0, tzinfo=timezone.utc)


def _player(db, username="time.one", mobile="9000088888"):
    return register_customer(
        db,
        username=username,
        password=TEST_PASSWORD,
        display_name="Time One",
        mobile=mobile,
    )


def test_recharge_adds_pc_time_and_session_close_is_free(db) -> None:
    seed(db)
    customer = _player(db)
    with staff_client(db, "CASHIER", "time-desk") as client:
        products = client.get("/time-products")
        sold = client.post(
            f"/customers/{customer.id}/time",
            json={"product_code": "PC-1H", "payment_method": "CASH"},
        )
        started = client.post(
            "/sessions",
            json={"station_code": "PC-04", "billing_mode": "ACCOUNT_TIME", "customer_id": str(customer.id)},
        )
        assert started.status_code == 201, started.text
        assert started.json()["customer_id"] == str(customer.id)
        assert started.json()["clock_started"] is False
        blocked = client.post(f"/sessions/{started.json()['id']}/extend", json={"duration_seconds": 3600})
        assert blocked.status_code == 422
        assert blocked.json()["detail"] == "Recharge this GD account. PC time is not added on the session"
        login = player_login(db, customer=customer, station=db.scalar(select(Station).where(Station.code == "PC-04")), now=START)
        assert login.clock_started_at == START
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={})
        takings = client.get("/reports/takings")
    assert products.status_code == 200
    assert {item["code"] for item in products.json()} >= {"PC-1H", "PC-3H", "PC-25H"}
    pc1h = next(item for item in products.json() if item["code"] == "PC-1H")
    expected = pc1h["current_price_rupees"]
    assert sold.status_code == 201, sold.text
    assert sold.json()["amount_rupees"] == expected
    assert ended.status_code == 200, ended.text
    assert ended.json()["final_amount_rupees"] == "0.00"
    time_lines = [item for item in takings.json()["payments"] if item["station_code"] == "TIME"]
    assert time_lines[0]["amount_rupees"] == expected
    assert remaining_seconds(db, customer.id) < 3600


def test_postpaid_and_guest_are_refused(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "time-block") as client:
        guest = client.post(
            "/sessions",
            json={"station_code": "PC-05", "billing_mode": "POSTPAID", "guest_label": "Walk-in"},
        )
        postpaid = client.post(
            "/sessions",
            json={"station_code": "PC-05", "billing_mode": "POSTPAID", "customer_id": "00000000-0000-4000-8000-000000000001"},
        )
    assert guest.status_code == 422
    assert postpaid.status_code in {404, 422}


def test_ps5_package_has_no_overtime_rupees(db) -> None:
    seed(db)
    customer = _player(db, username="time.ps5", mobile="9000088889")
    with staff_client(db, "CASHIER", "time-ps5") as client:
        started = client.post(
            "/sessions",
            json={
                "station_code": "PS5-01",
                "billing_mode": "PREPAID",
                "customer_id": str(customer.id),
                "package_code": "PS5-1H",
                "payment_method": "UPI",
            },
        )
        assert started.status_code == 201, started.text
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={})
    assert started.json()["hourly_rate_rupees"] == "200.00"
    assert ended.json()["final_amount_rupees"] == "200.00"


def test_same_day_pack_expires_at_kolkata_midnight(db) -> None:
    seed(db)
    customer = _player(db, username="time.pack", mobile="9000088890")
    cashier = create_user(
        db,
        username="time-pack",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    recharge(
        db,
        customer_id=str(customer.id),
        staff=cashier,
        product_code="PC-3H",
        payment_method=PaymentMethod.CASH,
        now=START,
    )
    assert remaining_seconds(db, customer.id, START) == 10800
    later = datetime(2026, 11, 30, 18, 31, tzinfo=timezone.utc)
    assert remaining_seconds(db, customer.id, later) == 0


def test_walk_up_login_with_no_time_claims_the_pc(db) -> None:
    seed(db)
    customer = _player(db, username="time.walk", mobile="9000088891")
    station = db.scalar(select(Station).where(Station.code == "PC-06"))
    play = player_login(db, customer=customer, station=station, now=START)
    assert play.player_logged_in_at == START
    assert play.clock_started_at is None
    assert play.station_id == station.id
    other = _player(db, username="time.wrong", mobile="9000088892")
    with pytest.raises(SessionError) as raised:
        player_login(db, customer=other, station=station, now=START)
    assert raised.value.status_code == 409


def test_assign_does_not_deduct_and_sixty_seconds_leave_3540(db) -> None:
    seed(db)
    customer = _player(db, username="time.clock", mobile="9000088893")
    staff = create_user(db, username="time-clock", password=TEST_PASSWORD, display_name="Desk", role_name="CASHIER", actor=None)
    recharge(db, customer_id=str(customer.id), staff=staff, product_code="PC-1H", payment_method=PaymentMethod.CASH, now=START)
    assigned = start_session(
        db,
        station_code="PC-07",
        staff=staff,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(customer.id),
        now=START,
    )
    assert assigned.clock_started_at is None
    assert remaining_seconds(db, customer.id, START) == 3600
    station = db.scalar(select(Station).where(Station.code == "PC-07"))
    play = player_login(db, customer=customer, station=station, now=START)
    assert play.clock_started_at == START
    ended = end_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(seconds=60))
    assert ended.final_amount_rupees == Decimal("0.00")
    assert remaining_seconds(db, customer.id, START + timedelta(seconds=60)) == 3540


def test_recharge_while_waiting_starts_the_clock(db) -> None:
    seed(db)
    customer = _player(db, username="time.wait", mobile="9000088894")
    station = db.scalar(select(Station).where(Station.code == "PC-08"))
    play = player_login(db, customer=customer, station=station, now=START)
    assert play.clock_started_at is None
    db.autoflush = False
    with staff_client(db, "CASHIER", "time-wait") as client:
        sold = client.post(f"/customers/{customer.id}/time", json={"product_code": "PC-1H", "payment_method": "UPI"})
    assert sold.status_code == 201, sold.text
    db.refresh(play)
    assert play.clock_started_at is not None


def test_office_sets_pc1h_happy_hour(db) -> None:
    seed(db)
    customer = _player(db, username="time.hh", mobile="9000088897")
    with staff_client(db, "CASHIER", "time-hh-till") as till:
        blocked = till.patch(
            "/time-products/00000000-0000-4000-8000-000000000001",
            json={"happy_hour_price_rupees": "140.00"},
        )
        listed = till.get("/time-products")
    assert blocked.status_code == 403
    pc1h = next(item for item in listed.json() if item["code"] == "PC-1H")
    assert pc1h["happy_hour_price_rupees"] == "150.00"
    assert pc1h["happy_hour_days"] == "1,2,3,4"
    assert pc1h["happy_hour_start_local"] == "11:00"

    with staff_client(db, "SUPER_ADMIN", "time-hh-office") as office:
        saved = office.patch(
            f"/time-products/{pc1h['id']}",
            json={
                "happy_hour_price_rupees": "140.00",
                "happy_hour_days": "1,2,3,4",
                "happy_hour_start_local": "11:00",
                "happy_hour_end_local": "16:00",
            },
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["happy_hour_price_rupees"] == "140.00"
        assert saved.json()["happy_hour_start_local"] == "11:00"

    staff = create_user(
        db,
        username="time-hh-cash",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    monday_open = datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)
    monday_closed = datetime(2026, 11, 30, 11, 30, tzinfo=timezone.utc)
    friday_noon = datetime(2026, 12, 4, 6, 30, tzinfo=timezone.utc)
    during = recharge(
        db,
        customer_id=str(customer.id),
        staff=staff,
        product_code="PC-1H",
        payment_method=PaymentMethod.UPI,
        now=monday_open,
    )
    after = recharge(
        db,
        customer_id=str(customer.id),
        staff=staff,
        product_code="PC-1H",
        payment_method=PaymentMethod.CASH,
        now=monday_closed,
    )
    friday = recharge(
        db,
        customer_id=str(customer.id),
        staff=staff,
        product_code="PC-1H",
        payment_method=PaymentMethod.CARD,
        now=friday_noon,
    )
    assert during.amount_rupees == Decimal("140.00")
    assert after.amount_rupees == Decimal("200.00")
    assert friday.amount_rupees == Decimal("200.00")


def test_wrong_account_on_an_assigned_pc_is_refused(db) -> None:
    seed(db)
    holder = _player(db, username="time.hold", mobile="9000088895")
    other = _player(db, username="time.other", mobile="9000088896")
    with staff_client(db, "CASHIER", "time-hold") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-09", "billing_mode": "ACCOUNT_TIME", "customer_id": str(holder.id)},
        )
    assert started.status_code == 201
    station = db.scalar(select(Station).where(Station.code == "PC-09"))
    with pytest.raises(SessionError) as raised:
        player_login(db, customer=other, station=station, now=START)
    assert raised.value.status_code == 409
