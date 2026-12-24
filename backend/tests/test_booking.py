from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.seed import seed
from app.db.session import get_db
from app.main import app
from app.models.enums import ReservationStatus
from app.models.reservation import Reservation
from tests.players import make_player
from tests.staff_client import TEST_PASSWORD, staff_client


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _customer_client(db, player):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    signed = client.post("/customers/login", json={"username": player.username, "password": TEST_PASSWORD})
    assert signed.status_code == 200, signed.text
    client.headers["Authorization"] = f"Bearer {signed.json()['access_token']}"
    return client


def test_booking_link_and_qr_stay_on_this_server(db) -> None:
    seed(db)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    try:
        link = client.get("/booking/link", headers={"X-Forwarded-Host": "192.168.1.20:5174", "X-Forwarded-Proto": "http"})
        qr = client.get("/booking/qr.svg")
    finally:
        app.dependency_overrides.clear()
    assert link.status_code == 200
    assert link.json()["url"] == "http://192.168.1.20:5174/book"
    assert qr.status_code == 200
    assert "svg" in qr.headers["content-type"]
    assert b"<svg" in qr.content


def test_localhost_booking_qr_uses_the_saved_cafe_lan_address(db) -> None:
    seed(db)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    try:
        learned = client.get("/booking/link", headers={"Host": "192.168.1.249:8000"})
        local = client.get("/booking/link", headers={"Host": "localhost:8000"})
        qr = client.get("/booking/qr.svg", headers={"Host": "127.0.0.1:8000"})
    finally:
        app.dependency_overrides.clear()
    assert learned.status_code == 200, learned.text
    assert learned.json()["url"] == "http://192.168.1.249:8000/book"
    assert local.json()["url"] == "http://192.168.1.249:8000/book"
    assert qr.status_code == 200
    assert b"<svg" in qr.content


def test_customer_can_book_own_account_and_the_desk_sees_the_hold(db) -> None:
    seed(db)
    player = make_player(db, username="book.me", display_name="Book Me")
    client = _customer_client(db, player)
    try:
        booked = client.post(
            "/booking",
            json={
                "station_code": "PC-11",
                "starts_at": (_now() + timedelta(hours=2)).isoformat(),
                "duration_seconds": 3600,
            },
        )
        assert booked.status_code == 201, booked.text
        assert booked.json()["holder_name"] == "Book Me"
        mine = client.get("/booking/mine")
        assert any(item["station_code"] == "PC-11" for item in mine.json())
        reservation_id = booked.json()["id"]
    finally:
        app.dependency_overrides.clear()

    reservation = db.get(Reservation, reservation_id)
    assert reservation is not None
    assert reservation.staff_user_id is None
    assert reservation.status == ReservationStatus.SCHEDULED

    with staff_client(db, "CASHIER", "book-desk") as desk:
        listed = desk.get("/reservations")
        assert any(item["holder_name"] == "Book Me" for item in listed.json())


def test_customer_cannot_cancel_someone_elses_hold_and_a_third_hold_is_refused(db) -> None:
    seed(db)
    first = make_player(db, username="book.one")
    second = make_player(db, username="book.two")
    owner = _customer_client(db, first)
    try:
        one = owner.post(
            "/booking",
            json={"station_code": "PC-10", "starts_at": (_now() + timedelta(hours=3)).isoformat(), "duration_seconds": 1800},
        )
        two = owner.post(
            "/booking",
            json={"station_code": "PC-09", "starts_at": (_now() + timedelta(hours=5)).isoformat(), "duration_seconds": 1800},
        )
        third = owner.post(
            "/booking",
            json={"station_code": "PC-08", "starts_at": (_now() + timedelta(hours=7)).isoformat(), "duration_seconds": 1800},
        )
        reservation_id = one.json()["id"]
    finally:
        app.dependency_overrides.clear()
    assert one.status_code == 201, one.text
    assert two.status_code == 201, two.text
    assert third.status_code == 409

    other = _customer_client(db, second)
    try:
        denied = other.post(f"/booking/{reservation_id}/cancel")
        cancelled = other.post("/booking", json={"station_code": "PC-07", "starts_at": (_now() + timedelta(hours=4)).isoformat(), "duration_seconds": 1800})
    finally:
        app.dependency_overrides.clear()
    assert denied.status_code == 404
    assert cancelled.status_code == 201, cancelled.text

    owner = _customer_client(db, first)
    try:
        gone = owner.post(f"/booking/{reservation_id}/cancel")
    finally:
        app.dependency_overrides.clear()
    assert gone.status_code == 200
    reservation = db.get(Reservation, reservation_id)
    assert reservation is not None
    assert reservation.status == ReservationStatus.CANCELLED


def test_later_hold_can_cover_a_station_that_is_in_session(db) -> None:
    seed(db)
    player = make_player(db, username="book.later")
    with staff_client(db, "CASHIER", "book-busy") as desk:
        started = desk.post(
            "/sessions",
            json={"station_code": "PS5-01", "billing_mode": "PREPAID", "customer_id": str(make_player(db).id), "package_code": "PS5-1H", "payment_method": "CASH"},
        )
        assert started.status_code == 201, started.text

    client = _customer_client(db, player)
    try:
        booked = client.post(
            "/booking",
            json={
                "station_code": "PS5-01",
                "starts_at": (_now() + timedelta(hours=4)).isoformat(),
                "duration_seconds": 3600,
            },
        )
    finally:
        app.dependency_overrides.clear()
    assert booked.status_code == 201, booked.text
