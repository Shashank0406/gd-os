from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.db.session import get_db
from app.models.agent import StationAgent
from app.models.enums import DeviceType, StationStatus
from app.models.identity import User
from app.models.station import Station
from app.schemas.catalog import StationOut
from app.services.agent import AgentError, desired_for_stations, pair_station
from app.services.stations import StationError, create_station, set_station_status

router = APIRouter(prefix="/stations", tags=["stations"])


class PairIn(BaseModel):
    mac_address: str
    hardware_uuid: str


class StatusIn(BaseModel):
    status: StationStatus
    reason: str | None = None


class StationIn(BaseModel):
    code: str
    display_name: str
    device_type: DeviceType


def _call(action):
    try:
        return action()
    except (AgentError, StationError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


def _one(db: Session, station: Station) -> StationOut:
    return _many(db, [station])[0]


def _many(db: Session, stations: list[Station]) -> list[StationOut]:
    desired = desired_for_stations(db, stations)
    agents = {}
    ids = [station.id for station in stations]
    if ids:
        agents = {
            row.station_id: row
            for row in db.scalars(select(StationAgent).where(StationAgent.station_id.in_(ids)))
        }
    out = []
    for station in stations:
        agent = agents.get(station.id)
        out.append(
            StationOut.model_validate(station).model_copy(
                update={
                    "agent_desired": desired[station.id],
                    "mac_address": None if agent is None else agent.mac_address,
                    "hardware_uuid": None if agent is None else agent.hardware_uuid,
                }
            )
        )
    return out


@router.post("", response_model=StationOut, status_code=201)
def add_station(
    body: StationIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("stations.manage")),
) -> StationOut:
    station = _call(
        lambda: create_station(
            db,
            code=body.code,
            display_name=body.display_name,
            device_type=body.device_type,
            staff=staff,
        )
    )
    return _one(db, station)


@router.get("", response_model=list[StationOut])
def list_stations(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("stations.read")),
) -> list[StationOut]:
    stations = list(db.scalars(select(Station).order_by(Station.code)))
    return _many(db, stations)


@router.post("/{station_code}/agent", status_code=201)
def pair_agent(
    station_code: str,
    body: PairIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("stations.manage")),
) -> dict[str, str]:
    paired = _call(
        lambda: pair_station(
            db,
            station_code=station_code,
            mac_address=body.mac_address,
            hardware_uuid=body.hardware_uuid,
            staff=staff,
        )
    )
    return {"station_code": station_code, "mac_address": paired.mac_address, "hardware_uuid": paired.hardware_uuid}


@router.post("/{station_code}/status", response_model=StationOut)
def change_status(
    station_code: str,
    body: StatusIn,
    db: Session = Depends(get_db),
    staff: User = Depends(require_permission("stations.manage")),
) -> StationOut:
    station = _call(
        lambda: set_station_status(
            db,
            station_code=station_code,
            status=body.status,
            reason=body.reason,
            staff=staff,
        )
    )
    return _one(db, station)
