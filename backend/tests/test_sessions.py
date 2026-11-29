from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.customer import Customer
from app.models.enums import BillingMode, DeviceType, PaymentMethod, StationStatus
from app.models.pricing import Package, PricingPlan
from app.models.station import Station
from app.services.access import create_user
from app.services.customers import register_customer
from app.services.sessions import SessionError, end_session, extend_session, move_session, pause_session, resume_session, set_player_message, start_session
from tests.staff_client import TEST_PASSWORD, staff_client

START = datetime(2026, 11, 22, 4, 0, tzinfo=timezone.utc)


def _cashier(db):
    return create_user(
        db,
        username="desk-sessions",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )


def test_postpaid_hour_keeps_the_starting_price(db) -> None:
    seed(db)
    staff = _cashier(db)
    play = start_session(
        db,
        station_code="PC-01",
        staff=staff,
        billing_mode=BillingMode.POSTPAID,
        guest_label="Guest",
        now=START,
    )
    plan = db.scalar(select(PricingPlan).where(PricingPlan.device_type == DeviceType.PC, PricingPlan.station_id.is_(None)))
    assert plan is not None
    plan.hourly_rate_rupees = Decimal("180.00")
    db.commit()

    ended = end_session(db, session_id=str(play.id), staff=staff, payment_method=PaymentMethod.CASH, now=START + timedelta(hours=1))

    assert ended.final_amount_rupees == Decimal("150.00")
    assert ended.hourly_rate_rupees == Decimal("150.00")
    station = db.get(Station, play.station_id)
    assert station is not None
    assert station.status == StationStatus.AVAILABLE


def test_second_start_on_the_same_station_is_rejected(db) -> None:
    seed(db)
    staff = _cashier(db)
    start_session(db, station_code="PC-02", staff=staff, billing_mode=BillingMode.POSTPAID, guest_label="One", now=START)
    with pytest.raises(SessionError) as raised:
        start_session(db, station_code="PC-02", staff=staff, billing_mode=BillingMode.POSTPAID, guest_label="Two", now=START)
    assert raised.value.status_code == 409


def test_cashier_workstation_cannot_start_a_session(db) -> None:
    seed(db)
    staff = _cashier(db)
    with pytest.raises(SessionError) as raised:
        start_session(db, station_code="CASHIER-01", staff=staff, billing_mode=BillingMode.POSTPAID, guest_label="Desk", now=START)
    assert raised.value.status_code == 422


def test_prepaid_package_does_not_refund_an_early_end_and_bills_overtime(db) -> None:
    seed(db)
    staff = _cashier(db)
    play = start_session(
        db,
        station_code="PS5-01",
        staff=staff,
        billing_mode=BillingMode.PREPAID,
        guest_label="PS guest",
        package_code="PS5-1H",
        payment_method=PaymentMethod.UPI,
        now=START,
    )
    early = end_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(minutes=20))
    assert early.final_amount_rupees == Decimal("250.00")

    package = db.scalar(select(Package).where(Package.code == "PS5-1H"))
    assert package is not None
    package.price_rupees = Decimal("999.00")
    db.commit()
    second = start_session(
        db,
        station_code="PS5-01",
        staff=staff,
        billing_mode=BillingMode.PREPAID,
        guest_label="PS guest 2",
        package_code="PS5-1H",
        payment_method=PaymentMethod.CASH,
        now=START,
    )
    overtime = end_session(
        db,
        session_id=str(second.id),
        staff=staff,
        payment_method=PaymentMethod.CASH,
        now=START + timedelta(hours=1, seconds=1),
    )
    assert overtime.package_price_rupees == Decimal("999.00")
    assert overtime.final_amount_rupees == Decimal("1003.17")


def test_prepaid_extension_is_charged_immediately(db) -> None:
    seed(db)
    staff = _cashier(db)
    play = start_session(
        db,
        station_code="SIM-01",
        staff=staff,
        billing_mode=BillingMode.PREPAID,
        guest_label="Racer",
        duration_seconds=3600,
        payment_method=PaymentMethod.CARD,
        now=START,
    )
    assert play.final_amount_rupees is None
    extended = extend_session(
        db,
        session_id=str(play.id),
        staff=staff,
        duration_seconds=1800,
        payment_method=PaymentMethod.CARD,
        now=START + timedelta(minutes=30),
    )
    ended = end_session(db, session_id=str(extended.id), staff=staff, now=START + timedelta(minutes=90))
    assert ended.final_amount_rupees == Decimal("1200.00")


def test_free_play_ends_at_zero(db) -> None:
    seed(db)
    staff = _cashier(db)
    play = start_session(db, station_code="PC-03", staff=staff, billing_mode=BillingMode.FREE_PLAY, guest_label="Comp", now=START)
    ended = end_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(hours=2))
    assert ended.final_amount_rupees == Decimal("0.00")


def test_one_customer_cannot_hold_two_stations(db) -> None:
    seed(db)
    staff = _cashier(db)
    customer = register_customer(db, username="session.player", password="player-pass-1", display_name="Player", mobile="9876500000")
    start_session(db, station_code="PC-04", staff=staff, billing_mode=BillingMode.POSTPAID, customer_id=str(customer.id), now=START)
    with pytest.raises(SessionError) as raised:
        start_session(db, station_code="PC-05", staff=staff, billing_mode=BillingMode.POSTPAID, customer_id=str(customer.id), now=START)
    assert raised.value.status_code == 409
    assert db.get(Customer, customer.id) is not None


def test_cashier_can_start_and_end_from_the_api(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "desk-api") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-06", "billing_mode": "POSTPAID", "guest_label": "Walk up"},
        )
        assert started.status_code == 201, started.text
        body = started.json()
        assert body["hourly_rate_rupees"] == "150.00"
        assert body["holder_name"] == "Walk up"
        assert body["remaining_seconds"] is None
        assert body["started_at_local"].endswith("+05:30")
        ended = client.post(f"/sessions/{body['id']}/end", json={"payment_method": "CASH"})
    assert ended.status_code == 200, ended.text
    assert ended.json()["final_amount_rupees"] == "2.50"
    assert ended.json()["amount_paid_rupees"] == "2.50"


def test_cashier_can_read_the_amount_due_before_ending(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "desk-due") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-08", "billing_mode": "POSTPAID", "guest_label": "Due check"},
        )
        assert started.status_code == 201, started.text
        quote = client.get(f"/sessions/{started.json()['id']}/due")
    assert quote.status_code == 200, quote.text
    assert quote.json()["final_amount_rupees"] == "2.50"
    assert quote.json()["amount_paid_rupees"] == "0.00"
    assert quote.json()["balance_rupees"] == "2.50"
    assert quote.json()["as_of_local"].endswith("+05:30")


def test_a_session_keeps_its_rate_when_moved(db) -> None:
    seed(db)
    staff = _cashier(db)
    play = start_session(
        db,
        station_code="PC-09",
        staff=staff,
        billing_mode=BillingMode.POSTPAID,
        guest_label="Mover",
        now=START,
    )
    session_id = play.id
    started = play.started_at
    moved = move_session(db, session_id=str(play.id), staff=staff, station_code="PC-10", now=START + timedelta(minutes=1))
    source = db.scalar(select(Station).where(Station.code == "PC-09"))
    target = db.scalar(select(Station).where(Station.code == "PC-10"))
    ended = end_session(
        db,
        session_id=str(moved.id),
        staff=staff,
        payment_method=PaymentMethod.CASH,
        now=START + timedelta(minutes=1),
    )

    assert moved.id == session_id
    assert moved.station_id == target.id
    assert moved.started_at == started
    assert moved.hourly_rate_rupees == Decimal("150.00")
    assert source.status == StationStatus.AVAILABLE
    assert target.status == StationStatus.AVAILABLE
    assert ended.final_amount_rupees == Decimal("2.50")


def test_move_rejects_a_busy_station_and_a_different_device(db) -> None:
    seed(db)
    staff = _cashier(db)
    play = start_session(
        db,
        station_code="PC-11",
        staff=staff,
        billing_mode=BillingMode.POSTPAID,
        guest_label="Stay",
        now=START,
    )
    start_session(db, station_code="PC-12", staff=staff, billing_mode=BillingMode.POSTPAID, guest_label="Busy", now=START)
    with pytest.raises(SessionError) as busy:
        move_session(db, session_id=str(play.id), staff=staff, station_code="PC-12")
    with pytest.raises(SessionError) as console:
        move_session(db, session_id=str(play.id), staff=staff, station_code="PS5-01")
    with pytest.raises(SessionError) as desk:
        move_session(db, session_id=str(play.id), staff=staff, station_code="CASHIER-01")
    assert busy.value.status_code == 409
    assert console.value.status_code == 422
    assert desk.value.status_code == 422


def test_cashier_can_move_a_session_from_the_api(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "desk-move") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-13", "billing_mode": "POSTPAID", "guest_label": "Shift"},
        )
        assert started.status_code == 201, started.text
        moved = client.post(f"/sessions/{started.json()['id']}/move", json={"station_code": "PC-14"})
        assert moved.status_code == 200, moved.text
        assert moved.json()["station_code"] == "PC-14"
        assert moved.json()["hourly_rate_rupees"] == "150.00"
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": "CASH"})
    assert ended.status_code == 200, ended.text
    assert ended.json()["station_code"] == "PC-14"
    assert ended.json()["final_amount_rupees"] == "2.50"


def test_active_sessions_name_the_player(db) -> None:
    seed(db)
    player = register_customer(
        db,
        username="named.player",
        password="player-pass-1",
        display_name="Named Player",
        mobile="9876500099",
    )
    with staff_client(db, "CASHIER", "desk-names") as client:
        guest = client.post(
            "/sessions",
            json={"station_code": "PC-06", "billing_mode": "POSTPAID", "guest_label": "Floor name"},
        )
        member = client.post(
            "/sessions",
            json={"station_code": "PC-07", "billing_mode": "POSTPAID", "customer_id": str(player.id)},
        )
        assert guest.status_code == 201, guest.text
        assert member.status_code == 201, member.text
        listed = client.get("/sessions/active")
        client.post(f"/sessions/{guest.json()['id']}/end", json={"payment_method": "CASH"})
        client.post(f"/sessions/{member.json()['id']}/end", json={"payment_method": "CASH"})
    assert listed.status_code == 200, listed.text
    names = {row["station_code"]: row["holder_name"] for row in listed.json()}
    assert names["PC-06"] == "Floor name"
    assert names["PC-07"] == "Named Player"


def test_prepaid_session_reports_time_left(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "desk-left") as client:
        started = client.post(
            "/sessions",
            json={
                "station_code": "PS5-01",
                "billing_mode": "PREPAID",
                "guest_label": "Hour left",
                "package_code": "PS5-1H",
                "payment_method": "CASH",
            },
        )
        assert started.status_code == 201, started.text
        listed = client.get("/sessions/active")
        client.post(f"/sessions/{started.json()['id']}/end", json={})
    row = next(item for item in listed.json() if item["station_code"] == "PS5-01")
    assert row["holder_name"] == "Hour left"
    assert row["purchased_seconds"] == 3600
    assert row["remaining_seconds"] is not None
    assert 3500 <= row["remaining_seconds"] <= 3600


def test_prepaid_overtime_has_no_time_left(db) -> None:
    seed(db)
    staff = _cashier(db)
    start_session(
        db,
        station_code="PS5-02",
        staff=staff,
        billing_mode=BillingMode.PREPAID,
        guest_label="Overtime",
        package_code="PS5-1H",
        payment_method=PaymentMethod.CASH,
        now=START,
    )
    with staff_client(db, "CASHIER", "desk-overtime") as client:
        listed = client.get("/sessions/active")
    row = next(item for item in listed.json() if item["station_code"] == "PS5-02")
    assert row["remaining_seconds"] == 0
    assert row["purchased_seconds"] == 3600


def test_active_sessions_include_the_amount_due(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "desk-tile-due") as client:
        postpaid = client.post(
            "/sessions",
            json={"station_code": "PC-06", "billing_mode": "POSTPAID", "guest_label": "Due tile"},
        )
        prepaid = client.post(
            "/sessions",
            json={
                "station_code": "PS5-01",
                "billing_mode": "PREPAID",
                "guest_label": "Paid tile",
                "package_code": "PS5-1H",
                "payment_method": "CASH",
            },
        )
        assert postpaid.status_code == 201, postpaid.text
        assert prepaid.status_code == 201, prepaid.text
        listed = client.get("/sessions/active")
        client.post(f"/sessions/{postpaid.json()['id']}/end", json={"payment_method": "CASH"})
        client.post(f"/sessions/{prepaid.json()['id']}/end", json={})
    assert listed.status_code == 200, listed.text
    by_station = {row["station_code"]: row for row in listed.json()}
    assert by_station["PC-06"]["balance_rupees"] == "2.50"
    assert by_station["PC-06"]["billing_increment_seconds"] == 60
    assert by_station["PC-06"]["minimum_duration_seconds"] == 60
    assert by_station["PC-06"]["package_price_rupees"] is None
    assert by_station["PS5-01"]["balance_rupees"] == "0.00"
    assert by_station["PS5-01"]["package_price_rupees"] == "250.00"


def test_a_pause_is_not_billed(db) -> None:
    seed(db)
    staff = _cashier(db)
    play = start_session(
        db,
        station_code="PC-09",
        staff=staff,
        billing_mode=BillingMode.POSTPAID,
        guest_label="Pause check",
        now=START,
    )
    pause_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(seconds=60))
    with pytest.raises(SessionError) as raised:
        pause_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(seconds=90))
    assert raised.value.status_code == 409
    resume_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(seconds=120))
    ended = end_session(
        db,
        session_id=str(play.id),
        staff=staff,
        payment_method=PaymentMethod.CASH,
        now=START + timedelta(seconds=180),
    )
    assert ended.final_amount_rupees == Decimal("5.00")
    assert ended.pause_seconds == 60
    assert ended.paused_at is None


def test_cashier_can_pause_and_resume_from_the_api(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "desk-pause") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-10", "billing_mode": "POSTPAID", "guest_label": "Hold"},
        )
        paused = client.post(f"/sessions/{started.json()['id']}/pause")
        again = client.post(f"/sessions/{started.json()['id']}/pause")
        resumed = client.post(f"/sessions/{started.json()['id']}/resume")
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": "CASH"})
    assert paused.status_code == 200, paused.text
    assert paused.json()["paused"] is True
    assert again.status_code == 409
    assert resumed.json()["paused"] is False
    assert ended.status_code == 200, ended.text
    assert ended.json()["final_amount_rupees"] == "2.50"


def test_cashier_can_lock_a_pc_without_pausing(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "desk-lock") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-12", "billing_mode": "POSTPAID", "guest_label": "Lock check"},
        )
        locked = client.post(f"/sessions/{started.json()['id']}/lock")
        again = client.post(f"/sessions/{started.json()['id']}/lock")
        console = client.post(
            "/sessions",
            json={"station_code": "PS5-03", "billing_mode": "POSTPAID", "guest_label": "No lock"},
        )
        refused = client.post(f"/sessions/{console.json()['id']}/lock")
        unlocked = client.post(f"/sessions/{started.json()['id']}/unlock")
        idle = client.post(f"/sessions/{started.json()['id']}/unlock")
        client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": "CASH"})
        client.post(f"/sessions/{console.json()['id']}/end", json={"payment_method": "CASH"})
    assert started.status_code == 201, started.text
    assert locked.status_code == 200, locked.text
    assert locked.json()["screen_locked"] is True
    assert locked.json()["paused"] is False
    assert again.status_code == 409
    assert refused.status_code == 422
    assert unlocked.json()["screen_locked"] is False
    assert idle.status_code == 409


def test_cashier_can_send_a_note_to_the_pc(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "desk-note") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-11", "billing_mode": "POSTPAID", "guest_label": "Note check"},
        )
        sent = client.post(f"/sessions/{started.json()['id']}/message", json={"text": "  Come to the desk.  "})
        too_long = client.post(f"/sessions/{started.json()['id']}/message", json={"text": "x" * 201})
        cleared = client.post(f"/sessions/{started.json()['id']}/message", json={"text": "  "})
        client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": "CASH"})
    assert sent.status_code == 200, sent.text
    assert sent.json()["player_message"] == "Come to the desk."
    assert too_long.status_code == 422
    assert cleared.json()["player_message"] is None


def test_cashier_can_change_who_is_playing(db) -> None:
    seed(db)
    member = register_customer(
        db,
        username="switch.player",
        password="player-pass-1",
        display_name="Named Player",
        mobile="9876500088",
    )
    busy = register_customer(
        db,
        username="busy.player",
        password="player-pass-1",
        display_name="Busy Player",
        mobile="9876500087",
    )
    staff = _cashier(db)
    start_session(
        db,
        station_code="PC-08",
        staff=staff,
        billing_mode=BillingMode.POSTPAID,
        customer_id=str(busy.id),
        now=datetime.now(timezone.utc),
    )
    with staff_client(db, "CASHIER", "desk-player") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-09", "billing_mode": "POSTPAID", "guest_label": "Old name"},
        )
        assert started.status_code == 201, started.text
        renamed = client.post(f"/sessions/{started.json()['id']}/player", json={"guest_label": "  New name  "})
        assigned = client.post(
            f"/sessions/{started.json()['id']}/player",
            json={"customer_id": str(member.id)},
        )
        refused = client.post(
            f"/sessions/{started.json()['id']}/player",
            json={"customer_id": str(busy.id)},
        )
        empty = client.post(f"/sessions/{started.json()['id']}/player", json={})
        client.post(f"/sessions/{started.json()['id']}/end", json={"payment_method": "CASH"})
        closed = client.post(f"/sessions/{started.json()['id']}/player", json={"guest_label": "Too late"})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["holder_name"] == "New name"
    assert renamed.json()["guest_label"] == "New name"
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["holder_name"] == "Named Player"
    assert assigned.json()["guest_label"] is None
    assert refused.status_code == 409
    assert empty.status_code == 422
    assert closed.status_code == 409


def test_customer_cannot_start_a_session(db) -> None:
    seed(db)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    try:
        registered = client.post(
            "/customers/register",
            json={
                "username": "no.session",
                "password": "player-pass-1",
                "display_name": "No Session",
                "mobile": "9876511111",
            },
        )
        token = registered.json()["access_token"]
        denied = client.post(
            "/sessions",
            headers={"Authorization": f"Bearer {token}"},
            json={"station_code": "PC-07", "billing_mode": "POSTPAID", "guest_label": "Nope"},
        )
    finally:
        app.dependency_overrides.clear()
    assert denied.status_code == 401
