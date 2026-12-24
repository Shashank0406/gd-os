from app.db.seed import seed
from tests.staff_client import staff_client


def test_venue_defaults_and_office_can_rename_the_cafe(db) -> None:
    seed(db)
    with staff_client(db, "CASHIER", "venue-till") as till:
        listed = till.get("/venue")
        blocked = till.patch("/venue", json={"cafe_name": "Other Cafe"})
    assert listed.status_code == 200, listed.text
    assert listed.json()["cafe_name"] == "Gamers District"
    assert listed.json()["timezone"] == "Asia/Kolkata"
    assert listed.json()["currency_symbol"] == "₹"
    assert blocked.status_code == 403

    with staff_client(db, "SUPER_ADMIN", "venue-office") as office:
        saved = office.patch(
            "/venue",
            json={"cafe_name": "Night Shift LAN", "currency_symbol": "₹", "timezone": "Asia/Kolkata"},
        )
        created = office.post(
            "/stations",
            json={"code": "PC-16", "display_name": "PC 16", "device_type": "PC"},
        )
        again = office.post(
            "/stations",
            json={"code": "PC-16", "display_name": "PC 16", "device_type": "PC"},
        )
    assert saved.status_code == 200, saved.text
    assert saved.json()["cafe_name"] == "Night Shift LAN"
    assert created.status_code == 201, created.text
    assert created.json()["code"] == "PC-16"
    assert created.json()["is_billable"] is True
    assert again.status_code == 409
