from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.enums import BillingMode, PaymentMethod, StationStatus
from app.models.station import Station
from app.services.access import create_user
from app.services.sessions import SessionError, end_session, move_session, pause_session, resume_session, set_player_message, start_session
from app.services.time_ledger import recharge, remaining_seconds
from tests.players import make_player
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


def test_second_start_on_the_same_station_is_rejected(db) -> None:
    seed(db)
    staff = _cashier(db)
    one = make_player(db, "session.one", "9876500101")
    two = make_player(db, "session.two", "9876500102")
    start_session(db, station_code="PC-02", staff=staff, billing_mode=BillingMode.ACCOUNT_TIME, customer_id=str(one.id), now=START)
    with pytest.raises(SessionError) as raised:
        start_session(db, station_code="PC-02", staff=staff, billing_mode=BillingMode.ACCOUNT_TIME, customer_id=str(two.id), now=START)
    assert raised.value.status_code == 409


def test_cashier_workstation_cannot_start_a_session(db) -> None:
    seed(db)
    staff = _cashier(db)
    customer = make_player(db, "session.desk", "9876500103")
    with pytest.raises(SessionError) as raised:
        start_session(
            db,
            station_code="CASHIER-01",
            staff=staff,
            billing_mode=BillingMode.ACCOUNT_TIME,
            customer_id=str(customer.id),
            now=START,
        )
    assert raised.value.status_code == 422


def test_ps5_package_keeps_the_paid_amount_with_no_overtime(db) -> None:
    seed(db)
    staff = _cashier(db)
    customer = make_player(db, "session.ps5", "9876500104")
    play = start_session(
        db,
        station_code="PS5-01",
        staff=staff,
        billing_mode=BillingMode.PREPAID,
        customer_id=str(customer.id),
        package_code="PS5-1H",
        payment_method=PaymentMethod.UPI,
        now=START,
    )
    early = end_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(minutes=20))
    assert early.final_amount_rupees == Decimal("200.00")
    second = start_session(
        db,
        station_code="PS5-01",
        staff=staff,
        billing_mode=BillingMode.PREPAID,
        customer_id=str(customer.id),
        package_code="PS5-1H",
        payment_method=PaymentMethod.CASH,
        now=START,
    )
    overtime = end_session(
        db,
        session_id=str(second.id),
        staff=staff,
        now=START + timedelta(hours=1, seconds=1),
    )
    assert overtime.package_price_rupees == Decimal("200.00")
    assert overtime.final_amount_rupees == Decimal("200.00")


def test_free_play_ends_at_zero(db) -> None:
    seed(db)
    staff = _cashier(db)
    customer = make_player(db, "session.comp", "9876500105")
    play = start_session(
        db,
        station_code="PC-03",
        staff=staff,
        billing_mode=BillingMode.FREE_PLAY,
        customer_id=str(customer.id),
        now=START,
    )
    ended = end_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(hours=2))
    assert ended.final_amount_rupees == Decimal("0.00")


def test_one_customer_cannot_hold_two_stations(db) -> None:
    seed(db)
    staff = _cashier(db)
    customer = make_player(db, "session.player", "9876500000")
    start_session(db, station_code="PC-04", staff=staff, billing_mode=BillingMode.ACCOUNT_TIME, customer_id=str(customer.id), now=START)
    with pytest.raises(SessionError) as raised:
        start_session(db, station_code="PC-05", staff=staff, billing_mode=BillingMode.ACCOUNT_TIME, customer_id=str(customer.id), now=START)
    assert raised.value.status_code == 409


def test_cashier_can_assign_a_pc_and_close_at_zero(db) -> None:
    seed(db)
    customer = make_player(db, "session.api", "9876500106")
    with staff_client(db, "CASHIER", "desk-api") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-06", "billing_mode": "ACCOUNT_TIME", "customer_id": str(customer.id)},
        )
        assert started.status_code == 201, started.text
        body = started.json()
        assert body["hourly_rate_rupees"] == "200.00"
        assert body["holder_name"] == customer.display_name
        assert body["clock_started"] is False
        assert body["started_at_local"].endswith("+05:30")
        ended = client.post(f"/sessions/{body['id']}/end", json={})
    assert ended.status_code == 200, ended.text
    assert ended.json()["final_amount_rupees"] == "0.00"


def test_amount_due_on_account_time_is_zero(db) -> None:
    seed(db)
    customer = make_player(db, "session.due", "9876500107")
    with staff_client(db, "CASHIER", "desk-due") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-08", "billing_mode": "ACCOUNT_TIME", "customer_id": str(customer.id)},
        )
        quote = client.get(f"/sessions/{started.json()['id']}/due")
    assert quote.status_code == 200, quote.text
    assert quote.json()["final_amount_rupees"] == "0.00"
    assert quote.json()["balance_rupees"] == "0.00"


def test_a_session_keeps_its_rate_when_moved(db) -> None:
    seed(db)
    staff = _cashier(db)
    customer = make_player(db, "session.move", "9876500108")
    play = start_session(
        db,
        station_code="PC-09",
        staff=staff,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(customer.id),
        now=START,
    )
    session_id = play.id
    started = play.started_at
    moved = move_session(db, session_id=str(play.id), staff=staff, station_code="PC-10", now=START + timedelta(minutes=1))
    source = db.scalar(select(Station).where(Station.code == "PC-09"))
    target = db.scalar(select(Station).where(Station.code == "PC-10"))
    ended = end_session(db, session_id=str(moved.id), staff=staff, now=START + timedelta(minutes=1))
    assert moved.id == session_id
    assert moved.station_id == target.id
    assert moved.started_at == started
    assert moved.hourly_rate_rupees == Decimal("200.00")
    assert source.status == StationStatus.AVAILABLE
    assert target.status == StationStatus.AVAILABLE
    assert ended.final_amount_rupees == Decimal("0.00")


def test_move_rejects_a_busy_station_and_a_different_device(db) -> None:
    seed(db)
    staff = _cashier(db)
    stay = make_player(db, "session.stay", "9876500109")
    busy = make_player(db, "session.busy", "9876500110")
    play = start_session(db, station_code="PC-11", staff=staff, billing_mode=BillingMode.ACCOUNT_TIME, customer_id=str(stay.id), now=START)
    start_session(db, station_code="PC-12", staff=staff, billing_mode=BillingMode.ACCOUNT_TIME, customer_id=str(busy.id), now=START)
    with pytest.raises(SessionError) as busy_err:
        move_session(db, session_id=str(play.id), staff=staff, station_code="PC-12")
    with pytest.raises(SessionError) as console:
        move_session(db, session_id=str(play.id), staff=staff, station_code="PS5-01")
    with pytest.raises(SessionError) as desk:
        move_session(db, session_id=str(play.id), staff=staff, station_code="CASHIER-01")
    assert busy_err.value.status_code == 409
    assert console.value.status_code == 422
    assert desk.value.status_code == 422


def test_cashier_can_move_a_session_from_the_api(db) -> None:
    seed(db)
    customer = make_player(db, "session.shift", "9876500111")
    with staff_client(db, "CASHIER", "desk-move") as client:
        started = client.post(
            "/sessions",
            json={"station_code": "PC-13", "billing_mode": "ACCOUNT_TIME", "customer_id": str(customer.id)},
        )
        moved = client.post(f"/sessions/{started.json()['id']}/move", json={"station_code": "PC-14"})
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={})
    assert moved.status_code == 200, moved.text
    assert moved.json()["station_code"] == "PC-14"
    assert ended.json()["final_amount_rupees"] == "0.00"


def test_active_sessions_name_the_player(db) -> None:
    seed(db)
    player = make_player(db, "named.player", "9876500099", "Named Player")
    other = make_player(db, "other.player", "9876500098", "Other Player")
    with staff_client(db, "CASHIER", "desk-names") as client:
        first = client.post("/sessions", json={"station_code": "PC-06", "billing_mode": "ACCOUNT_TIME", "customer_id": str(other.id)})
        second = client.post("/sessions", json={"station_code": "PC-07", "billing_mode": "ACCOUNT_TIME", "customer_id": str(player.id)})
        listed = client.get("/sessions/active")
        client.post(f"/sessions/{first.json()['id']}/end", json={})
        client.post(f"/sessions/{second.json()['id']}/end", json={})
    names = {row["station_code"]: row["holder_name"] for row in listed.json()}
    assert names["PC-06"] == "Other Player"
    assert names["PC-07"] == "Named Player"


def test_ps5_session_reports_time_left(db) -> None:
    seed(db)
    customer = make_player(db, "session.left", "9876500112")
    with staff_client(db, "CASHIER", "desk-left") as client:
        started = client.post(
            "/sessions",
            json={
                "station_code": "PS5-01",
                "billing_mode": "PREPAID",
                "customer_id": str(customer.id),
                "package_code": "PS5-1H",
                "payment_method": "CASH",
            },
        )
        listed = client.get("/sessions/active")
        client.post(f"/sessions/{started.json()['id']}/end", json={})
    row = next(item for item in listed.json() if item["station_code"] == "PS5-01")
    assert row["purchased_seconds"] == 3600
    assert 3500 <= row["remaining_seconds"] <= 3600
    assert row["balance_rupees"] == "0.00"
    assert row["package_price_rupees"] == "200.00"


def test_a_pause_does_not_use_pc_time(db) -> None:
    seed(db)
    staff = _cashier(db)
    customer = make_player(db, "session.pause", "9876500113")
    recharge(db, customer_id=str(customer.id), staff=staff, product_code="PC-1H", payment_method=PaymentMethod.CASH, now=START)
    play = start_session(
        db,
        station_code="PC-09",
        staff=staff,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(customer.id),
        now=START,
        player_logged_in=True,
    )
    pause_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(seconds=60))
    with pytest.raises(SessionError) as raised:
        pause_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(seconds=90))
    assert raised.value.status_code == 409
    resume_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(seconds=120))
    ended = end_session(db, session_id=str(play.id), staff=staff, now=START + timedelta(seconds=180))
    assert ended.final_amount_rupees == Decimal("0.00")
    assert ended.pause_seconds == 60
    assert remaining_seconds(db, customer.id, START + timedelta(seconds=180)) == 3480


def test_cashier_can_pause_and_resume_from_the_api(db) -> None:
    seed(db)
    customer = make_player(db, "session.hold", "9876500114")
    with staff_client(db, "CASHIER", "desk-pause") as client:
        started = client.post("/sessions", json={"station_code": "PC-10", "billing_mode": "ACCOUNT_TIME", "customer_id": str(customer.id)})
        paused = client.post(f"/sessions/{started.json()['id']}/pause")
        again = client.post(f"/sessions/{started.json()['id']}/pause")
        resumed = client.post(f"/sessions/{started.json()['id']}/resume")
        ended = client.post(f"/sessions/{started.json()['id']}/end", json={})
    assert paused.json()["paused"] is True
    assert again.status_code == 409
    assert resumed.json()["paused"] is False
    assert ended.json()["final_amount_rupees"] == "0.00"


def test_cashier_can_lock_a_pc_without_pausing(db) -> None:
    seed(db)
    pc_player = make_player(db, "session.lock", "9876500115")
    ps_player = make_player(db, "session.nlock", "9876500116")
    with staff_client(db, "CASHIER", "desk-lock") as client:
        started = client.post("/sessions", json={"station_code": "PC-12", "billing_mode": "ACCOUNT_TIME", "customer_id": str(pc_player.id)})
        locked = client.post(f"/sessions/{started.json()['id']}/lock")
        again = client.post(f"/sessions/{started.json()['id']}/lock")
        console = client.post(
            "/sessions",
            json={
                "station_code": "PS5-03",
                "billing_mode": "PREPAID",
                "customer_id": str(ps_player.id),
                "package_code": "PS5-1H",
                "payment_method": "CASH",
            },
        )
        refused = client.post(f"/sessions/{console.json()['id']}/lock")
        unlocked = client.post(f"/sessions/{started.json()['id']}/unlock")
        idle = client.post(f"/sessions/{started.json()['id']}/unlock")
        client.post(f"/sessions/{started.json()['id']}/end", json={})
        client.post(f"/sessions/{console.json()['id']}/end", json={})
    assert locked.json()["screen_locked"] is True
    assert locked.json()["paused"] is False
    assert again.status_code == 409
    assert refused.status_code == 422
    assert unlocked.json()["screen_locked"] is False
    assert idle.status_code == 409


def test_cashier_can_send_a_note_to_the_pc(db) -> None:
    seed(db)
    customer = make_player(db, "session.note", "9876500117")
    with staff_client(db, "CASHIER", "desk-note") as client:
        started = client.post("/sessions", json={"station_code": "PC-11", "billing_mode": "ACCOUNT_TIME", "customer_id": str(customer.id)})
        sent = client.post(f"/sessions/{started.json()['id']}/message", json={"text": "  Come to the desk.  "})
        too_long = client.post(f"/sessions/{started.json()['id']}/message", json={"text": "x" * 201})
        cleared = client.post(f"/sessions/{started.json()['id']}/message", json={"text": "  "})
        client.post(f"/sessions/{started.json()['id']}/end", json={})
    assert sent.json()["player_message"] == "Come to the desk."
    assert too_long.status_code == 422
    assert cleared.json()["player_message"] is None


def test_cashier_can_change_who_is_playing(db) -> None:
    seed(db)
    member = make_player(db, "switch.player", "9876500088", "Named Player")
    busy = make_player(db, "busy.player", "9876500087", "Busy Player")
    staff = _cashier(db)
    start_session(db, station_code="PC-08", staff=staff, billing_mode=BillingMode.ACCOUNT_TIME, customer_id=str(busy.id), now=datetime.now(timezone.utc))
    holder = make_player(db, "old.player", "9876500118", "Old Name")
    with staff_client(db, "CASHIER", "desk-player") as client:
        started = client.post("/sessions", json={"station_code": "PC-09", "billing_mode": "ACCOUNT_TIME", "customer_id": str(holder.id)})
        guest = client.post(f"/sessions/{started.json()['id']}/player", json={"guest_label": "  New name  "})
        assigned = client.post(f"/sessions/{started.json()['id']}/player", json={"customer_id": str(member.id)})
        refused = client.post(f"/sessions/{started.json()['id']}/player", json={"customer_id": str(busy.id)})
        empty = client.post(f"/sessions/{started.json()['id']}/player", json={})
        client.post(f"/sessions/{started.json()['id']}/end", json={})
        closed = client.post(f"/sessions/{started.json()['id']}/player", json={"customer_id": str(member.id)})
    assert guest.status_code == 422
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["holder_name"] == "Named Player"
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
            json={"station_code": "PC-07", "billing_mode": "ACCOUNT_TIME", "customer_id": registered.json()["customer"]["id"]},
        )
    finally:
        app.dependency_overrides.clear()
    assert denied.status_code == 401


def test_sim_thirty_switches_to_happy_hour_in_the_window(db) -> None:
    seed(db)
    staff = _cashier(db)
    customer = make_player(db, "session.simhh", "9876500199")
    monday_open = datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)
    monday_closed = datetime(2026, 11, 30, 11, 30, tzinfo=timezone.utc)
    during = start_session(
        db,
        station_code="SIM-01",
        staff=staff,
        billing_mode=BillingMode.PREPAID,
        customer_id=str(customer.id),
        package_code="SIM-30",
        payment_method=PaymentMethod.CASH,
        now=monday_open,
    )
    assert during.package_code == "SIM-30-HH"
    assert during.package_price_rupees == Decimal("400.00")
    end_session(db, session_id=str(during.id), staff=staff, now=monday_open + timedelta(minutes=1))
    after = start_session(
        db,
        station_code="SIM-01",
        staff=staff,
        billing_mode=BillingMode.PREPAID,
        customer_id=str(customer.id),
        package_code="SIM-30-HH",
        payment_method=PaymentMethod.UPI,
        now=monday_closed,
    )
    assert after.package_code == "SIM-30"
    assert after.package_price_rupees == Decimal("600.00")
    end_session(db, session_id=str(after.id), staff=staff, now=monday_closed + timedelta(minutes=1))
