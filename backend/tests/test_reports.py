from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.enums import BillingMode, PaymentMethod
from app.services.access import create_user
from app.services.reports import utilisation_for
from app.services.sessions import end_session, move_session, start_session
from tests.players import make_player
from tests.staff_client import TEST_PASSWORD, staff_client

IST_MIDNIGHT_UTC = datetime(2026, 11, 21, 18, 30, tzinfo=timezone.utc)
NEXT_MIDNIGHT_UTC = datetime(2026, 11, 22, 18, 30, tzinfo=timezone.utc)
MORNING_UTC = datetime(2026, 11, 22, 4, 0, tzinfo=timezone.utc)


def test_takings_follow_the_kolkata_day(db) -> None:
    seed(db)
    cashier = create_user(
        db,
        username="report-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    from app.services.time_ledger import recharge

    midnight_player = make_player(db)
    recharge(
        db,
        customer_id=str(midnight_player.id),
        staff=cashier,
        product_code="PC-1H",
        payment_method=PaymentMethod.UPI,
        now=IST_MIDNIGHT_UTC,
    )
    start_session(
        db,
        station_code="PC-10",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(midnight_player.id),
        now=IST_MIDNIGHT_UTC,
    )
    morning = start_session(
        db,
        station_code="PC-09",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=MORNING_UTC,
    )
    end_session(
        db,
        session_id=str(morning.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=MORNING_UTC + timedelta(minutes=1),
    )
    late = start_session(
        db,
        station_code="PC-11",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=NEXT_MIDNIGHT_UTC,
    )
    end_session(
        db,
        session_id=str(late.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=NEXT_MIDNIGHT_UTC,
    )

    with staff_client(db, "CASHIER", "report-reader") as client:
        today = client.get("/reports/takings?date=2026-11-22")
        tomorrow = client.get("/reports/takings?date=2026-11-23")
        empty = client.get("/reports/takings?date=2026-11-01")

    assert today.status_code == 200, today.text
    body = today.json()
    assert body["timezone"] == "Asia/Kolkata"
    assert body["total_rupees"] == "200.00"
    amounts = {item["method"]: item["amount_rupees"] for item in body["by_method"]}
    assert amounts == {"CASH": "0.00", "UPI": "200.00", "CARD": "0.00", "FREE": "0.00"}
    assert [item["station_code"] for item in body["payments"]] == ["TIME"]
    assert body["payments"][0]["recorded_at_local"].endswith("+05:30")
    assert tomorrow.json()["total_rupees"] == "0.00"
    assert tomorrow.json()["payments"] == []
    assert empty.json()["total_rupees"] == "0.00"
    assert empty.json()["payments"] == []


def test_utilisation_is_time_in_use_and_splits_at_kolkata_midnight(db) -> None:
    seed(db)
    cashier = create_user(
        db,
        username="use-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    short = start_session(
        db,
        station_code="PC-07",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=MORNING_UTC,
    )
    ended = end_session(
        db,
        session_id=str(short.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=MORNING_UTC + timedelta(seconds=30),
    )
    assert ended.final_amount_rupees == Decimal("0.00")
    crossing = start_session(
        db,
        station_code="PC-12",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=NEXT_MIDNIGHT_UTC - timedelta(minutes=10),
    )
    end_session(
        db,
        session_id=str(crossing.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=NEXT_MIDNIGHT_UTC + timedelta(minutes=10),
    )

    first = utilisation_for(db, date(2026, 11, 22), now=NEXT_MIDNIGHT_UTC + timedelta(minutes=10))
    second = utilisation_for(db, date(2026, 11, 23), now=NEXT_MIDNIGHT_UTC + timedelta(minutes=10))
    by_code = {row["station_code"]: row for row in first["stations"]}
    assert "CASHIER-01" not in by_code
    assert by_code["PC-07"]["occupied_seconds"] == 30
    assert by_code["PC-12"]["occupied_seconds"] == 600
    assert by_code["PC-01"]["occupied_seconds"] == 0
    next_day = {row["station_code"]: row["occupied_seconds"] for row in second["stations"]}
    assert next_day["PC-12"] == 600
    assert next_day["PC-07"] == 0

    with staff_client(db, "CASHIER", "use-reader") as client:
        report = client.get("/reports/utilisation?date=2026-11-22")
    assert report.status_code == 200, report.text
    body = report.json()
    assert body["timezone"] == "Asia/Kolkata"
    assert body["occupied_seconds"] == 630


def test_utilisation_splits_when_a_session_moves(db) -> None:
    seed(db)
    cashier = create_user(
        db,
        username="move-use-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    play = start_session(
        db,
        station_code="PC-05",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=MORNING_UTC,
    )
    move_session(db, session_id=str(play.id), staff=cashier, station_code="PC-06", now=MORNING_UTC + timedelta(seconds=40))
    end_session(
        db,
        session_id=str(play.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=MORNING_UTC + timedelta(seconds=100),
    )
    report = utilisation_for(db, date(2026, 11, 22), now=MORNING_UTC + timedelta(minutes=10))
    by_code = {row["station_code"]: row for row in report["stations"]}
    assert by_code["PC-05"]["occupied_seconds"] == 40
    assert by_code["PC-06"]["occupied_seconds"] == 60
    assert by_code["PC-05"]["session_count"] == 1
    assert by_code["PC-06"]["session_count"] == 1
    assert report["occupied_seconds"] == 100


def test_day_report_splits_revenue_occupancy_and_staff_actions(db) -> None:
    seed(db)
    cashier = create_user(
        db,
        username="day-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    from app.services.time_ledger import recharge

    morning_player = make_player(db)
    lot = recharge(
        db,
        customer_id=str(morning_player.id),
        staff=cashier,
        product_code="PC-1H",
        payment_method=PaymentMethod.UPI,
        now=MORNING_UTC,
    )
    sold = f"{lot.amount_rupees:.2f}"
    play = start_session(
        db,
        station_code="PC-07",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(morning_player.id),
        now=MORNING_UTC,
    )
    end_session(
        db,
        session_id=str(play.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=MORNING_UTC + timedelta(minutes=30),
    )
    live_player = make_player(db)
    recharge(
        db,
        customer_id=str(live_player.id),
        staff=cashier,
        product_code="PC-1H",
        payment_method=PaymentMethod.CASH,
        now=datetime.now(timezone.utc),
    )

    with staff_client(db, "MANAGER", "day-manager") as client:
        report = client.get("/reports/day?date=2026-11-22")
        today = client.get("/reports/day")
        denied_day = None
    with staff_client(db, "CASHIER", "day-cashier") as client:
        denied_day = client.get("/reports/day?date=2026-11-22")

    assert report.status_code == 200, report.text
    body = report.json()
    assert body["timezone"] == "Asia/Kolkata"
    assert body["takings"]["total_rupees"] == sold
    hours = {row["hour"]: row for row in body["revenue_by_hour"]}
    assert hours[9]["amount_rupees"] == sold
    assert hours[9]["payment_count"] == 1
    assert hours[10]["amount_rupees"] == "0.00"
    packages = {row["code"]: row for row in body["revenue_by_package"]}
    assert packages["PC-1H"]["count"] == 1
    assert packages["PC-1H"]["amount_rupees"] == sold
    assert packages["PC-1H"]["kind"] == "TIME"
    pc07 = {row["station_code"]: row for row in body["occupancy"]["stations"]}
    assert pc07["PC-07"]["occupied_seconds"] == 1800
    assert body["occupancy"]["billable_stations"] == 20
    assert body["occupancy"]["occupied_seconds"] == 1800
    assert body["occupancy"]["available_seconds"] == 20 * 86400
    assert float(body["occupancy"]["occupancy_percent"]) > 0
    assert today.status_code == 200, today.text
    actions = {row["action"]: row["count"] for row in today.json()["staff_actions"]["by_action"]}
    assert actions["time.recharged"] >= 1
    actors = {row["username"]: row["count"] for row in today.json()["staff_actions"]["by_actor"]}
    assert actors["day-desk"] >= 1
    assert denied_day.status_code == 403


def test_customer_cannot_read_takings(db) -> None:
    seed(db)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    try:
        registered = client.post(
            "/customers/register",
            json={
                "username": "no.report",
                "password": "player-pass-1",
                "display_name": "No Report",
                "mobile": "9876533333",
            },
        )
        token = registered.json()["access_token"]
        denied = client.get("/reports/takings", headers={"Authorization": f"Bearer {token}"})
        denied_use = client.get("/reports/utilisation", headers={"Authorization": f"Bearer {token}"})
        denied_day = client.get("/reports/day", headers={"Authorization": f"Bearer {token}"})
    finally:
        app.dependency_overrides.clear()
    assert denied.status_code == 401
    assert denied_use.status_code == 401
    assert denied_day.status_code == 401
