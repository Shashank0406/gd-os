from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.db.seed import seed
from app.models.enums import DeviceType, StationStatus
from app.models.pricing import Package, PriceChangeLog, PricingPlan, PricingSchedule
from app.models.play_app import PlayApp
from app.models.station import Station
from tests.staff_client import staff_client


def test_seed_creates_the_cafe_catalog(db) -> None:
    result = seed(db)

    assert result.stations_inserted == 21
    assert result.plans_inserted == 3
    assert result.packages_inserted == 5
    assert result.memberships_inserted == 1
    assert result.time_products_inserted == 6
    assert result.play_apps_inserted == 13
    cs2 = db.scalar(select(PlayApp).where(PlayApp.code == "cs2"))
    assert cs2 is not None
    assert r"Steam\userdata" in (cs2.save_allowlist or "")
    assert db.scalar(select(func.count()).select_from(Station)) == 21

    codes = set(db.scalars(select(Station.code)))
    assert codes == {f"PC-{index:02d}" for index in range(1, 16)} | {
        "PS5-01",
        "PS5-02",
        "PS5-03",
        "SIM-01",
        "SIM-02",
        "CASHIER-01",
    }

    cashier = db.scalar(select(Station).where(Station.code == "CASHIER-01"))
    assert cashier is not None
    assert cashier.device_type == DeviceType.ADMIN_WORKSTATION
    assert cashier.is_customer_station is False
    assert cashier.is_billable is False
    assert cashier.status == StationStatus.AVAILABLE

    rates = {
        plan.device_type: plan.hourly_rate_rupees
        for plan in db.scalars(select(PricingPlan).where(PricingPlan.station_id.is_(None)))
    }
    assert rates == {
        DeviceType.PC: Decimal("200.00"),
        DeviceType.PS5: Decimal("200.00"),
        DeviceType.RACING_SIMULATOR: Decimal("800.00"),
    }
    assert db.scalar(select(func.count()).select_from(PricingPlan).where(PricingPlan.device_type == DeviceType.ADMIN_WORKSTATION)) == 0

    packages = {
        package.code: package.price_rupees
        for package in db.scalars(select(Package).where(Package.is_active.is_(True)))
    }
    assert packages["PS5-1H"] == Decimal("200.00")
    assert packages["SIM-15"] == Decimal("350.00")
    assert packages["SIM-30"] == Decimal("600.00")
    assert packages["SIM-60"] == Decimal("1000.00")
    assert packages["SIM-30-HH"] == Decimal("400.00")
    assert db.scalar(select(func.count()).select_from(PricingSchedule)) == 0
    assert db.scalar(select(func.count()).select_from(PriceChangeLog)) == 18


def test_seed_again_does_not_change_an_edited_price(db) -> None:
    seed(db)
    plan = db.scalar(
        select(PricingPlan).where(
            PricingPlan.device_type == DeviceType.PC,
            PricingPlan.station_id.is_(None),
        )
    )
    assert plan is not None
    plan.hourly_rate_rupees = Decimal("180.00")
    db.commit()

    second = seed(db)

    assert second.stations_inserted == 0
    assert second.plans_inserted == 0
    assert second.packages_inserted == 0
    assert second.memberships_inserted == 0
    db.refresh(plan)
    assert plan.hourly_rate_rupees == Decimal("180.00")


def test_admin_workstation_cannot_be_billable(db) -> None:
    db.add(
        Station(
            code="CASHIER-99",
            display_name="Bad cashier",
            device_type=DeviceType.ADMIN_WORKSTATION,
            status=StationStatus.AVAILABLE,
            is_customer_station=False,
            is_billable=True,
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_only_one_active_default_plan_per_device(db) -> None:
    seed(db)
    db.add(
        PricingPlan(
            name="Second PC default",
            device_type=DeviceType.PC,
            station_id=None,
            hourly_rate_rupees=Decimal("160.00"),
            billing_increment_seconds=60,
            minimum_duration_seconds=60,
            is_active=True,
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_pricing_endpoint_reads_the_database(db) -> None:
    seed(db)
    plan = db.scalar(
        select(PricingPlan).where(
            PricingPlan.device_type == DeviceType.PS5,
            PricingPlan.station_id.is_(None),
        )
    )
    assert plan is not None
    plan.hourly_rate_rupees = Decimal("275.00")
    db.commit()

    with staff_client(db, "CASHIER", "cashier-read") as client:
        response = client.get("/pricing")

    assert response.status_code == 200
    body = response.json()
    ps5 = next(item for item in body["plans"] if item["device_type"] == "PS5" and item["station_id"] is None)
    assert ps5["hourly_rate_rupees"] == "275.00"
    assert "hourly_rate_paise" not in ps5
    assert body["schedule_count"] == 0
    assert isinstance(body["happy_hour_open"], bool)


def test_station_list_marks_cashier_separately(db) -> None:
    seed(db)

    with staff_client(db, "CASHIER", "cashier-stations") as client:
        response = client.get("/stations")

    assert response.status_code == 200
    stations = response.json()
    assert len(stations) == 21
    cashier = next(item for item in stations if item["code"] == "CASHIER-01")
    assert cashier["is_billable"] is False
    assert cashier["is_customer_station"] is False
    assert all(item["is_billable"] for item in stations if item["code"] != "CASHIER-01")
