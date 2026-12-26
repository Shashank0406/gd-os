from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.agent import router as agent_router
from app.api.audit import router as audit_router
from app.api.booking import router as booking_router
from app.api.auth import router as auth_router
from app.api.customers import router as customers_router
from app.api.memberships import router as memberships_router
from app.api.pricing import router as pricing_router
from app.api.reservations import router as reservations_router
from app.api.reports import router as reports_router
from app.api.sessions import router as sessions_router
from app.api.staff import router as staff_router
from app.api.stations import router as stations_router
from app.api.play_apps import router as play_apps_router
from app.api.pos import router as pos_router
from app.api.time_products import router as time_products_router
from app.api.venue import router as venue_router
from app.core.config import get_settings
from app.db.session import get_db

settings = get_settings()

app = FastAPI(
    title="GD OS",
    summary="Gamers District Operating System",
    version="0.84.0",
)
app.include_router(auth_router)
app.include_router(customers_router)
app.include_router(memberships_router)
app.include_router(sessions_router)
app.include_router(staff_router)
app.include_router(audit_router)
app.include_router(stations_router)
app.include_router(agent_router)
app.include_router(pricing_router)
app.include_router(reports_router)
app.include_router(reservations_router)
app.include_router(time_products_router)
app.include_router(play_apps_router)
app.include_router(pos_router)
app.include_router(venue_router)
app.include_router(booking_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Process liveness. This does not check PostgreSQL."""
    return {
        "status": "ok",
        "service": settings.service_name,
        "product": settings.product_name,
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "version": app.version,
    }


@app.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    """Database readiness. Billing data is readable when this returns ok."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


def _cashier_static_dir() -> Path | None:
    for candidate in (Path("/app/static"), Path(__file__).resolve().parents[2] / "static"):
        if (candidate / "index.html").is_file():
            return candidate
    return None


_cashier_static = _cashier_static_dir()
if _cashier_static is not None:
    _assets = _cashier_static / "assets"
    if _assets.is_dir():
        app.mount("/assets", StaticFiles(directory=_assets), name="cashier-assets")
    _covers = _cashier_static / "covers"
    if _covers.is_dir():
        app.mount("/covers", StaticFiles(directory=_covers), name="play-covers")
    _videos = _cashier_static / "videos"
    if _videos.is_dir():
        app.mount("/videos", StaticFiles(directory=_videos), name="play-videos")
    _login_bg = _cashier_static / "login-bg.mp4"
    if _login_bg.is_file():

        @app.get("/login-bg.mp4", include_in_schema=False)
        def login_background() -> FileResponse:
            return FileResponse(_login_bg, media_type="video/mp4")

    @app.get("/", include_in_schema=False)
    def cashier_app() -> FileResponse:
        return FileResponse(_cashier_static / "index.html")

    @app.get("/play", include_in_schema=False)
    def play_app() -> FileResponse:
        return FileResponse(_cashier_static / "index.html")

    @app.get("/book", include_in_schema=False)
    def book_app() -> FileResponse:
        return FileResponse(_cashier_static / "index.html")

    @app.get("/verify-email", include_in_schema=False)
    def verify_email_app() -> FileResponse:
        return FileResponse(_cashier_static / "index.html")

    @app.get("/account", include_in_schema=False)
    def account_app() -> FileResponse:
        return FileResponse(_cashier_static / "index.html")
