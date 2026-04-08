"""
API router for Route endpoints.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_redis
from app.models.domain import Route
from app.services.route_service import RouteService
from app.services.schedule_service import ScheduleService

router = APIRouter(prefix="/api/v1/routes", tags=["Routes"])


def _route_service(db: Session = Depends(get_db), redis=Depends(get_redis)):
    return RouteService(db, redis)


def _schedule_service(db: Session = Depends(get_db), redis=Depends(get_redis)):
    return ScheduleService(db, redis)


# ── Endpoints ────────────────────────────────────────────────


@router.get(
    "",
    response_model=list[Route],
    summary="Search routes",
)
def list_routes(
    q: str | None = Query(None, description="Search by line name/number"),
    agency_id: str | None = Query(None, description="Filter by agency"),
    route_type: int | None = Query(None, description="Filter by route type"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    svc: RouteService = Depends(_route_service),
):
    """Search / list routes with optional filters."""
    return svc.search_routes(
        query=q, agency_id=agency_id,
        route_type=route_type, limit=limit, offset=offset,
    )


@router.get(
    "/{route_id}",
    response_model=Route,
    summary="Get route by ID",
)
def get_route(
    route_id: int,
    svc: RouteService = Depends(_route_service),
):
    """Get details for a single route."""
    route = svc.get_route(route_id)
    if route is None:
        raise HTTPException(status_code=404, detail="Route not found")
    return route


@router.get(
    "/{route_id}/stops",
    summary="Stops on route",
)
def route_stops(
    route_id: int,
    svc: RouteService = Depends(_route_service),
):
    """Get the ordered list of stops for a route."""
    stops = svc.get_route_stops(route_id)
    if not stops:
        raise HTTPException(status_code=404, detail="Route not found or has no stops")
    return stops


@router.get(
    "/{route_id}/schedule",
    summary="Route schedule",
)
def route_schedule(
    route_id: int,
    date: str | None = Query(None, description="Date (YYYY-MM-DD)"),
    svc: ScheduleService = Depends(_schedule_service),
):
    """Get the full schedule for a route on a given date."""
    result = svc.get_schedule_for_route(route_id, date_str=date)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result
