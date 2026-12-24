"""Initial café catalog.

These numbers are inserted into PostgreSQL once. Billing and the API read the
tables, not this module. Running the seed again inserts rows that are missing
and leaves existing prices unchanged.
"""

from dataclasses import dataclass
from datetime import time
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import DeviceType, StationStatus
from app.services.access import ensure_access
from app.models.enums import TimeValidity
from app.models.membership import MembershipPlan
from app.models.pricing import Package, PriceChangeLog, PricingPlan
from app.models.enums import PosCategory
from app.models.play_app import PlayApp
from app.models.pos import PosItem
from app.models.time_ledger import TimeProduct
from app.models.station import Station
from app.schemas.money import rupees, rupees_text

SEED_ACTOR = "system-seed"
DEFAULT_INCREMENT_SECONDS = 60
DEFAULT_MINIMUM_SECONDS = 60

STATIONS: tuple[tuple[str, str, DeviceType, bool, bool], ...] = tuple(
    [(f"PC-{index:02d}", f"PC {index:02d}", DeviceType.PC, True, True) for index in range(1, 16)]
    + [
        ("PS5-01", "PS5 01", DeviceType.PS5, True, True),
        ("PS5-02", "PS5 02", DeviceType.PS5, True, True),
        ("PS5-03", "PS5 03", DeviceType.PS5, True, True),
        ("SIM-01", "Simulator 01", DeviceType.RACING_SIMULATOR, True, True),
        ("SIM-02", "Simulator 02", DeviceType.RACING_SIMULATOR, True, True),
        ("CASHIER-01", "Cashier 01", DeviceType.ADMIN_WORKSTATION, False, False),
    ]
)

DEFAULT_PLANS: tuple[tuple[str, DeviceType, Decimal], ...] = (
    ("Gaming PC default", DeviceType.PC, rupees("200")),
    ("PS5 default", DeviceType.PS5, rupees("200")),
    ("Racing simulator default", DeviceType.RACING_SIMULATOR, rupees("800")),
)

PACKAGES: tuple[tuple[str, str, DeviceType, int, Decimal, int], ...] = (
    ("PS5-1H", "PS5 1 hour", DeviceType.PS5, 3600, rupees("200"), 1),
    ("SIM-15", "Quick race 15 min", DeviceType.RACING_SIMULATOR, 900, rupees("350"), 1),
    ("SIM-30", "Sim session 30 min", DeviceType.RACING_SIMULATOR, 1800, rupees("600"), 2),
    ("SIM-60", "Sim session 60 min", DeviceType.RACING_SIMULATOR, 3600, rupees("1000"), 3),
    ("SIM-30-HH", "Sim happy hour 30 min", DeviceType.RACING_SIMULATOR, 1800, rupees("400"), 4),
)

PLAY_APPS: tuple[tuple[str, str, str, str, str, int], ...] = (
    ("steam", "Steam", "apps", "Library", "steam://open/games", 1),
    ("discord", "Discord", "apps", "Chat", "discord://", 2),
    ("riot", "Riot", "apps", "Riot Client", "riotclient://", 3),
    ("epic", "Epic", "apps", "Epic Games", "com.epicgames.launcher://", 4),
    ("valorant", "Valorant", "games", "Riot", "riotclient://", 10),
    ("gta", "GTA", "games", "Steam", "steam://rungameid/271590", 11),
    ("cs2", "CS2", "games", "Steam", "steam://rungameid/730", 12),
    ("dota2", "Dota 2", "games", "Steam", "steam://rungameid/570", 13),
    ("games", "All games", "games", "Steam library", "steam://open/games", 99),
)

POS_ITEMS: tuple[tuple[str, str, PosCategory, str, int], ...] = (
    ("WATER", "Water", PosCategory.DRINK, "20.00", 1),
    ("COLA", "Cola", PosCategory.DRINK, "40.00", 2),
    ("TEA", "Tea", PosCategory.DRINK, "25.00", 3),
    ("CHIPS", "Chips", PosCategory.SNACK, "30.00", 4),
)


@dataclass(frozen=True)
class SeedResult:
    stations_inserted: int
    plans_inserted: int
    packages_inserted: int
    memberships_inserted: int
    time_products_inserted: int
    play_apps_inserted: int
    pos_items_inserted: int


def seed(session: Session) -> SeedResult:
    stations_inserted = _seed_stations(session)
    plans_inserted = _seed_plans(session)
    packages_inserted = _seed_packages(session)
    memberships_inserted = _seed_memberships(session)
    time_products_inserted = _seed_time_products(session)
    play_apps_inserted = _seed_play_apps(session)
    pos_items_inserted = _seed_pos_items(session)
    from app.services.venue_settings import ensure_venue

    ensure_venue(session)
    ensure_access(session)
    session.commit()
    return SeedResult(
        stations_inserted,
        plans_inserted,
        packages_inserted,
        memberships_inserted,
        time_products_inserted,
        play_apps_inserted,
        pos_items_inserted,
    )


def _seed_stations(session: Session) -> int:
    inserted = 0
    for code, display_name, device_type, is_customer, is_billable in STATIONS:
        exists = session.scalar(select(Station.id).where(Station.code == code))
        if exists is not None:
            continue
        session.add(
            Station(
                code=code,
                display_name=display_name,
                device_type=device_type,
                status=StationStatus.AVAILABLE,
                is_customer_station=is_customer,
                is_billable=is_billable,
            )
        )
        inserted += 1
    session.flush()
    return inserted


def _seed_plans(session: Session) -> int:
    inserted = 0
    for name, device_type, hourly_rate_rupees in DEFAULT_PLANS:
        exists = session.scalar(
            select(PricingPlan.id).where(
                PricingPlan.device_type == device_type,
                PricingPlan.station_id.is_(None),
            )
        )
        if exists is not None:
            continue
        plan = PricingPlan(
            name=name,
            device_type=device_type,
            station_id=None,
            hourly_rate_rupees=hourly_rate_rupees,
            billing_increment_seconds=DEFAULT_INCREMENT_SECONDS,
            minimum_duration_seconds=DEFAULT_MINIMUM_SECONDS,
            is_active=True,
        )
        session.add(plan)
        session.flush()
        _log_initial_price(session, "pricing_plan", plan.id, "hourly_rate_rupees", hourly_rate_rupees)
        inserted += 1
    return inserted


def _seed_packages(session: Session) -> int:
    inserted = 0
    for code, name, device_type, duration_seconds, price_rupees, sort_order in PACKAGES:
        exists = session.scalar(select(Package.id).where(Package.code == code))
        if exists is not None:
            continue
        package = Package(
            code=code,
            name=name,
            device_type=device_type,
            duration_seconds=duration_seconds,
            price_rupees=price_rupees,
            is_active=True,
            sort_order=sort_order,
        )
        session.add(package)
        session.flush()
        _log_initial_price(session, "package", package.id, "price_rupees", price_rupees)
        inserted += 1
    return inserted


def _seed_time_products(session: Session) -> int:
    catalog = (
        ("PC-1H", "PC 1 hour", 3600, rupees("200"), rupees("150"), "1,2,3,4", TimeValidity.DAYS, 1, 1),
        ("PC-3H", "PC 3 hours same day", 10800, rupees("550"), None, None, TimeValidity.SAME_DAY, None, 2),
        ("PC-5H", "PC 5 hours same day", 18000, rupees("800"), None, None, TimeValidity.SAME_DAY, None, 3),
        ("PC-8H", "PC 8 hours same day", 28800, rupees("1000"), None, None, TimeValidity.SAME_DAY, None, 4),
        ("PC-25H", "PC 25 hour bank", 90000, rupees("3000"), None, None, TimeValidity.DAYS, 30, 5),
        ("PC-100H", "PC 100 hour bank", 360000, rupees("10000"), None, None, TimeValidity.DAYS, 90, 6),
    )
    inserted = 0
    for code, name, duration, price, happy, days, validity, validity_days, sort_order in catalog:
        exists = session.scalar(select(TimeProduct.id).where(TimeProduct.code == code))
        if exists is not None:
            continue
        product = TimeProduct(
            code=code,
            name=name,
            duration_seconds=duration,
            price_rupees=price,
            happy_hour_price_rupees=happy,
            happy_hour_days=days,
            happy_hour_start_local=None if happy is None else time(11, 0),
            happy_hour_end_local=None if happy is None else time(16, 0),
            validity=validity,
            validity_days=validity_days,
            is_active=True,
            sort_order=sort_order,
        )
        session.add(product)
        session.flush()
        _log_initial_price(session, "time_product", product.id, "price_rupees", price)
        inserted += 1
    return inserted


def _seed_memberships(session: Session) -> int:
    exists = session.scalar(select(MembershipPlan.id).where(MembershipPlan.code == "MEMBER"))
    if exists is not None:
        return 0
    plan = MembershipPlan(
        code="MEMBER",
        name="Member",
        duration_days=30,
        price_rupees=rupees("999"),
        pc_hourly_rate_rupees=rupees("120"),
        ps5_hourly_rate_rupees=rupees("200"),
        sim_hourly_rate_rupees=rupees("640"),
        is_active=True,
    )
    session.add(plan)
    session.flush()
    _log_initial_price(session, "membership_plan", plan.id, "price_rupees", rupees("999"))
    _log_initial_price(session, "membership_plan", plan.id, "pc_hourly_rate_rupees", rupees("120"))
    _log_initial_price(session, "membership_plan", plan.id, "ps5_hourly_rate_rupees", rupees("200"))
    _log_initial_price(session, "membership_plan", plan.id, "sim_hourly_rate_rupees", rupees("640"))
    return 1


def _seed_play_apps(session: Session) -> int:
    inserted = 0
    for code, name, group_name, blurb, launch_uri, sort_order in PLAY_APPS:
        exists = session.scalar(select(PlayApp.id).where(PlayApp.code == code))
        if exists is not None:
            continue
        session.add(
            PlayApp(
                code=code,
                name=name,
                group_name=group_name,
                blurb=blurb,
                launch_uri=launch_uri,
                sort_order=sort_order,
                is_active=True,
            )
        )
        inserted += 1
    extras = (
        ("obs", "OBS", "apps", "Stream", 20),
        ("chrome", "Chrome", "apps", "Browser", 21),
        ("battlenet", "Battle.net", "apps", "Battle.net", 22),
        ("ea", "EA", "apps", "EA App", 23),
    )
    for code, name, group_name, blurb, sort_order in extras:
        exists = session.scalar(select(PlayApp.id).where(PlayApp.code == code))
        if exists is not None:
            continue
        session.add(
            PlayApp(
                code=code,
                name=name,
                group_name=group_name,
                blurb=blurb,
                launch_uri="local",
                sort_order=sort_order,
                is_active=False,
                launch_kind="executable",
                account_mode="own",
            )
        )
        inserted += 1
    cs2 = session.scalar(select(PlayApp).where(PlayApp.code == "cs2"))
    if cs2 is not None and not (cs2.save_allowlist or "").strip():
        cs2.save_allowlist = "saves"
    return inserted


def _seed_pos_items(session: Session) -> int:
    inserted = 0
    for code, name, category, price, sort_order in POS_ITEMS:
        exists = session.scalar(select(PosItem.id).where(PosItem.code == code))
        if exists is not None:
            continue
        session.add(
            PosItem(
                code=code,
                name=name,
                category=category,
                price_rupees=rupees(price),
                is_active=True,
                sort_order=sort_order,
            )
        )
        inserted += 1
    session.flush()
    return inserted


def _log_initial_price(session: Session, entity_type: str, entity_id, field_name: str, value: Decimal) -> None:
    session.add(
        PriceChangeLog(
            entity_type=entity_type,
            entity_id=entity_id,
            field_name=field_name,
            old_value=None,
            new_value=rupees_text(value),
            actor_label=SEED_ACTOR,
            note="initial catalog",
        )
    )


def main() -> None:
    from app.db.session import get_session_factory

    with get_session_factory()() as session:
        result = seed(session)
    print(
        "seed complete "
        f"stations={result.stations_inserted} "
        f"plans={result.plans_inserted} "
        f"packages={result.packages_inserted} "
        f"memberships={result.memberships_inserted} "
        f"time_products={result.time_products_inserted} "
        f"play_apps={result.play_apps_inserted} "
        f"pos_items={result.pos_items_inserted}"
    )


if __name__ == "__main__":
    main()
