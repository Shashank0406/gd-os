from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.db.session import get_db
from app.models.identity import User
from app.services.venue_settings import VenueError, ensure_venue, update_venue, venue_out

router = APIRouter(tags=["venue"])


class VenueOut(BaseModel):
    cafe_name: str
    timezone: str
    currency_code: str
    currency_symbol: str
    payment_methods: list[str]
    lan_host: str = ""


class VenueIn(BaseModel):
    cafe_name: str | None = None
    timezone: str | None = None
    currency_code: str | None = None
    currency_symbol: str | None = None
    payment_methods: list[str] | None = None
    lan_host: str | None = None


@router.get("/venue", response_model=VenueOut)
def read_venue(db: Session = Depends(get_db)) -> VenueOut:
    return VenueOut.model_validate(venue_out(ensure_venue(db)))


@router.patch("/venue", response_model=VenueOut)
def save_venue(
    body: VenueIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("pricing.write")),
) -> VenueOut:
    try:
        venue = update_venue(
            db,
            actor=actor,
            cafe_name=body.cafe_name,
            timezone=body.timezone,
            currency_code=body.currency_code,
            currency_symbol=body.currency_symbol,
            payment_methods=body.payment_methods,
            lan_host=body.lan_host,
            fields=set(body.model_fields_set),
        )
    except VenueError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return VenueOut.model_validate(venue_out(venue))
