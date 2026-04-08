"""
API router for Stop endpoints.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_redis
from app.models.domain import Stop, StopWithDistance, StopArrival
from app.services.stop_service import StopService
from app.services.route_service import RouteService
from app.services.schedule_service import ScheduleService

router = APIRouter(prefix="/api/v1/stops", tags=["Stops"])


def _stop_service(db: Session = Depends(get_db), redis=Depends(get_redis)):
    return StopService(db, redis)


def _route_service(db: Session = Depends(get_db), redis=Depends(get_redis)):
    return RouteService(db, redis)


def _schedule_service(db: Session = Depends(get_db), redis=Depends(get_redis)):
    return ScheduleService(db, redis)


# ── Endpoints ────────────────────────────────────────────────


@router.get(
    "",
    response_model=list[Stop],
    summary="Search stops",
)
def list_stops(
    q: str | None = Query(None, description="Search by name or code"),
    lat: float | None = Query(None, description="Latitude for geo filter"),
    lon: float | None = Query(None, description="Longitude for geo filter"),
    radius_km: float = Query(0.5, description="Search radius in km"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    svc: StopService = Depends(_stop_service),
):
    """Search / list stops with optional text and location filters."""
    return svc.search_stops(
        query=q, lat=lat, lon=lon,
        radius_km=radius_km, limit=limit, offset=offset,
    )


@router.get(
    "/nearby",
    response_model=list[StopWithDistance],
    summary="Nearby stops",
)
def nearby_stops(
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude"),
    radius_km: float = Query(0.5, ge=0.1, le=10.0),
    limit: int = Query(50, ge=1, le=200),
    svc: StopService = Depends(_stop_service),
):
    """Get stops within radius of coordinates, sorted by distance."""
    return svc.get_stops_nearby(lat, lon, radius_km, limit=limit)


@router.get(
    "/{stop_id}",
    response_model=Stop,
    summary="Get stop by ID",
)
def get_stop(
    stop_id: int,
    svc: StopService = Depends(_stop_service),
):
    """Get details for a single stop."""
    stop = svc.get_stop(stop_id)
    if stop is None:
        raise HTTPException(status_code=404, detail="Stop not found")
    return stop


@router.get(
    "/{stop_id}/routes",
    response_model=list,
    summary="Routes at stop",
)
def routes_at_stop(
    stop_id: int,
    svc: RouteService = Depends(_route_service),
):
    """Get all routes (bus lines) serving this stop."""
    return svc.get_routes_for_stop(stop_id)


@router.get(
    "/{stop_id}/arrivals",
    response_model=list[StopArrival],
    summary="Arrivals at stop",
)
def arrivals_at_stop(
    stop_id: int,
    date: str | None = Query(None, description="Date (YYYY-MM-DD)"),
    start_time: str | None = Query(None, description="Start time (HH:MM:SS)"),
    end_time: str | None = Query(None, description="End time (HH:MM:SS)"),
    svc: ScheduleService = Depends(_schedule_service),
):
    """Get scheduled arrivals at a stop, optionally within a time window."""
    return svc.get_arrivals_at_stop(
        stop_id, date_str=date,
        start_time=start_time, end_time=end_time,
    )
