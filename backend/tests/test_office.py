from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.enums import BillingMode, DeviceType, PaymentMethod
from app.models.pricing import Package, PricingPlan
from app.models.station import Station
from app.services.access import create_user
from app.services.sessions import end_session, start_session
from tests.players import make_player
from tests.staff_client import TEST_PASSWORD, staff_client

START = datetime(2026, 11, 29, 10, 0, tzinfo=timezone.utc)


def test_cashier_cannot_open_staff_or_audit(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "office-cashier") as client:
        staff = client.get("/staff")
        audit = client.get("/audit")
    assert staff.status_code == 403
    assert audit.status_code == 403


def test_manager_reads_staff_and_audit_but_cannot_change_a_package(db) -> None:
    seed(db)
    package = db.scalar(select(Package).where(Package.code == "PS5-1H"))
    assert package is not None
    with staff_client(db, "MANAGER", "office-manager") as client:
        people = client.get("/staff")
        audit = client.get("/audit")
        denied = client.patch(f"/pricing/packages/{package.id}", json={"price_rupees": "275.00"})
    assert people.status_code == 200
    assert any(item["username"] == "office-manager" for item in people.json())
    assert audit.status_code == 200
    assert denied.status_code == 403
    db.refresh(package)
    assert package.price_rupees == Decimal("200.00")


def test_package_price_change_applies_to_new_sessions_only(db) -> None:
    seed(db)
    package = db.scalar(select(Package).where(Package.code == "PS5-1H"))
    assert package is not None
    cashier = create_user(
        db,
        username="office-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    play = start_session(
        db,
        station_code="PS5-02",
        staff=cashier,
        billing_mode=BillingMode.PREPAID,
        customer_id=str(make_player(db).id),
        package_code="PS5-1H",
        payment_method=PaymentMethod.CASH,
        now=START,
    )
    with staff_client(db, "SUPER_ADMIN", "office-admin") as client:
        changed = client.patch(f"/pricing/packages/{package.id}", json={"price_rupees": "275.00"})
        audit = client.get("/audit")
    assert changed.status_code == 200, changed.text
    assert changed.json()["price_rupees"] == "275.00"
    assert any(item["created_at_local"].endswith("+05:30") for item in audit.json())
    assert "pricing.package_updated" in [item["action"] for item in audit.json()]
    ended = end_session(
        db,
        session_id=str(play.id),
        staff=cashier,
        payment_method=None,
        now=START + timedelta(minutes=10),
    )
    assert ended.final_amount_rupees == Decimal("200.00")
    later = start_session(
        db,
        station_code="PS5-03",
        staff=cashier,
        billing_mode=BillingMode.PREPAID,
        customer_id=str(make_player(db).id),
        package_code="PS5-1H",
        payment_method=PaymentMethod.CASH,
        now=START + timedelta(hours=1),
    )
    assert later.package_price_rupees == Decimal("275.00")


def test_a_new_minimum_applies_only_to_new_sessions(db) -> None:
    seed(db)
    plan = db.scalar(
        select(PricingPlan).where(PricingPlan.device_type == DeviceType.PC, PricingPlan.station_id.is_(None))
    )
    assert plan is not None
    cashier = create_user(
        db,
        username="rules-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    play = start_session(
        db,
        station_code="PC-08",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=START,
    )
    with staff_client(db, "SUPER_ADMIN", "rules-admin") as client:
        changed = client.patch(
            f"/pricing/plans/{plan.id}",
            json={"billing_increment_seconds": 120, "minimum_duration_seconds": 120},
        )
        denied = None
    with staff_client(db, "CASHIER", "rules-cashier") as client:
        denied = client.patch(f"/pricing/plans/{plan.id}", json={"minimum_duration_seconds": 180})
    assert changed.status_code == 200, changed.text
    assert changed.json()["billing_increment_seconds"] == 120
    assert changed.json()["minimum_duration_seconds"] == 120
    assert denied.status_code == 403
    ended = end_session(
        db,
        session_id=str(play.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=START,
    )
    assert ended.final_amount_rupees == Decimal("0.00")
    later = start_session(
        db,
        station_code="PC-09",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=START + timedelta(minutes=1),
    )
    later_end = end_session(
        db,
        session_id=str(later.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=START + timedelta(minutes=1),
    )
    assert later_end.final_amount_rupees == Decimal("0.00")
    assert later_end.billing_increment_seconds == 120
    assert later_end.minimum_duration_seconds == 120


def test_customer_cannot_read_staff(db) -> None:
    seed(db)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    try:
        registered = client.post(
            "/customers/register",
            json={
                "username": "no.office",
                "password": "player-pass-1",
                "display_name": "No Office",
                "mobile": "9876552222",
            },
        )
        token = registered.json()["access_token"]
        denied = client.get("/staff", headers={"Authorization": f"Bearer {token}"})
    finally:
        app.dependency_overrides.clear()
    assert denied.status_code == 401


def test_deactivated_staff_cannot_sign_in_or_use_a_token(db) -> None:
    seed(db)
    cashier = create_user(
        db,
        username="desk-gone",
        password=TEST_PASSWORD,
        display_name="Desk Gone",
        role_name="CASHIER",
        actor=None,
        bootstrap=True,
    )
    cashier_id = str(cashier.id)

    def override_db():
        yield db

    probe = TestClient(app)
    app.dependency_overrides[get_db] = override_db
    try:
        signed_in = probe.post("/auth/login", json={"username": "desk-gone", "password": TEST_PASSWORD})
        assert signed_in.status_code == 200
        old_token = signed_in.json()["access_token"]
    finally:
        app.dependency_overrides.clear()

    with staff_client(db, "SUPER_ADMIN", "office-owner") as owner:
        people = owner.get("/staff").json()
        owner_id = next(item["id"] for item in people if item["username"] == "office-owner")
        self_denied = owner.post(f"/staff/{owner_id}/deactivate")
        stopped = owner.post(f"/staff/{cashier_id}/deactivate")
        audit = owner.get("/audit")

    app.dependency_overrides[get_db] = override_db
    try:
        login = probe.post("/auth/login", json={"username": "desk-gone", "password": TEST_PASSWORD})
        using_token = probe.get("/stations", headers={"Authorization": f"Bearer {old_token}"})
    finally:
        app.dependency_overrides.clear()

    with staff_client(db, "MANAGER", "office-lead") as manager:
        manager_denied = manager.post(f"/staff/{cashier_id}/deactivate")
    with staff_client(db, "CASHIER", "office-till") as till:
        till_denied = till.post(f"/staff/{cashier_id}/deactivate")
    with staff_client(db, "SUPER_ADMIN", "office-owner-two") as owner:
        restored = owner.post(f"/staff/{cashier_id}/reactivate")

    app.dependency_overrides[get_db] = override_db
    try:
        back = probe.post("/auth/login", json={"username": "desk-gone", "password": TEST_PASSWORD})
    finally:
        app.dependency_overrides.clear()

    assert self_denied.status_code == 409
    assert stopped.status_code == 200
    assert stopped.json()["is_active"] is False
    assert login.status_code == 401
    assert login.json()["detail"] == "Invalid username or password"
    assert using_token.status_code == 401
    assert manager_denied.status_code == 403
    assert till_denied.status_code == 403
    assert any(item["action"] == "staff.deactivated" for item in audit.json())
    assert restored.status_code == 200
    assert restored.json()["is_active"] is True
    assert back.status_code == 200


def test_station_override_applies_only_to_new_sessions_on_that_station(db) -> None:
    seed(db)
    target = db.scalar(select(Station).where(Station.code == "PC-10"))
    other = db.scalar(select(Station).where(Station.code == "PC-11"))
    cashier_desk = db.scalar(select(Station).where(Station.code == "CASHIER-01"))
    assert target is not None and other is not None and cashier_desk is not None
    cashier = create_user(
        db,
        username="override-desk",
        password=TEST_PASSWORD,
        display_name="Desk",
        role_name="CASHIER",
        actor=None,
    )
    play = start_session(
        db,
        station_code="PC-10",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=START,
    )
    with staff_client(db, "SUPER_ADMIN", "override-admin") as client:
        set_rate = client.post(
            f"/pricing/stations/{target.id}/override",
            json={"hourly_rate_rupees": "180.00"},
        )
        denied_desk = None
        audit = client.get("/audit")
    with staff_client(db, "CASHIER", "override-till") as client:
        denied_desk = client.post(
            f"/pricing/stations/{target.id}/override",
            json={"hourly_rate_rupees": "200.00"},
        )
        blocked = client.post(f"/pricing/stations/{cashier_desk.id}/override", json={"hourly_rate_rupees": "10.00"})
    assert set_rate.status_code == 200, set_rate.text
    assert set_rate.json()["hourly_rate_rupees"] == "180.00"
    assert set_rate.json()["station_id"] == str(target.id)
    assert denied_desk.status_code == 403
    assert blocked.status_code == 403
    with staff_client(db, "SUPER_ADMIN", "override-admin-two") as client:
        cashier_blocked = client.post(
            f"/pricing/stations/{cashier_desk.id}/override",
            json={"hourly_rate_rupees": "10.00"},
        )
    assert cashier_blocked.status_code == 422
    ended = end_session(
        db,
        session_id=str(play.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=START,
    )
    assert ended.final_amount_rupees == Decimal("0.00")
    later = start_session(
        db,
        station_code="PC-10",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=START + timedelta(minutes=5),
    )
    later_end = end_session(
        db,
        session_id=str(later.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=START + timedelta(minutes=5),
    )
    neighbour = start_session(
        db,
        station_code="PC-11",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=START + timedelta(minutes=6),
    )
    neighbour_end = end_session(
        db,
        session_id=str(neighbour.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=START + timedelta(minutes=6),
    )
    assert later_end.final_amount_rupees == Decimal("0.00")
    assert later_end.hourly_rate_rupees == Decimal("180.00")
    assert neighbour_end.final_amount_rupees == Decimal("0.00")
    assert neighbour_end.hourly_rate_rupees == Decimal("200.00")
    assert any(item["action"] == "pricing.override_set" for item in audit.json())
    with staff_client(db, "SUPER_ADMIN", "override-clear") as client:
        cleared = client.post(f"/pricing/stations/{target.id}/override/clear")
    assert cleared.status_code == 204
    restored = start_session(
        db,
        station_code="PC-10",
        staff=cashier,
        billing_mode=BillingMode.ACCOUNT_TIME,
        customer_id=str(make_player(db).id),
        now=START + timedelta(minutes=7),
    )
    restored_end = end_session(
        db,
        session_id=str(restored.id),
        staff=cashier,
        payment_method=PaymentMethod.CASH,
        now=START + timedelta(minutes=7),
    )
    assert restored_end.final_amount_rupees == Decimal("0.00")
    assert restored_end.hourly_rate_rupees == Decimal("200.00")
