"""
API router for Schedule / Trip endpoints.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_redis
from app.models.domain import StopTime, StopArrival
from app.services.schedule_service import ScheduleService

router = APIRouter(prefix="/api/v1/schedules", tags=["Schedules"])


def _schedule_service(db: Session = Depends(get_db), redis=Depends(get_redis)):
    return ScheduleService(db, redis)


@router.get(
    "/trip/{trip_id}",
    response_model=list[StopTime],
    summary="Trip stop times",
)
def trip_stop_times(
    trip_id: str,
    svc: ScheduleService = Depends(_schedule_service),
):
    """Get all stop times for a specific trip, ordered by sequence."""
    times = svc.get_trip_stop_times(trip_id)
    if not times:
        raise HTTPException(status_code=404, detail="Trip not found")
    return times


@router.get(
    "/arrivals",
    response_model=list[StopArrival],
    summary="Arrivals at stops",
)
def arrivals(
    stop_ids: str = Query(
        ...,
        description="Comma-separated stop IDs",
    ),
    date: str | None = Query(None, description="Date (YYYY-MM-DD)"),
    start_time: str | None = Query(None, description="Start time (HH:MM:SS)"),
    end_time: str | None = Query(None, description="End time (HH:MM:SS)"),
    svc: ScheduleService = Depends(_schedule_service),
):
    """Get arrivals across multiple stops (batch query)."""
    try:
        ids = [int(s.strip()) for s in stop_ids.split(",")]
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="stop_ids must be comma-separated integers",
        )

    all_arrivals: list[StopArrival] = []
    for sid in ids[:20]:  # Cap at 20 stops per request
        all_arrivals.extend(
            svc.get_arrivals_at_stop(
                sid, date_str=date,
                start_time=start_time, end_time=end_time,
            )
        )

    # Sort by arrival time across all stops
    all_arrivals.sort(key=lambda a: a.arrival_time)
    return all_arrivals
