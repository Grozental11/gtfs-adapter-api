"""
Service layer for Schedule / Trip operations.

Handles the complex join logic between trips, stop_times, and calendar
to answer questions like "what buses arrive at stop X on date Y?"
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.domain import (
    Trip,
    StopTime,
    StopArrival,
    TripDetail,
    Route,
)
from app.repositories.trip_repository import TripRepository
from app.repositories.route_repository import RouteRepository

logger = logging.getLogger(__name__)


class ScheduleService:
    """Business logic for schedule and trip queries."""

    def __init__(self, session: Session, redis_client=None) -> None:
        self._trip_repo = TripRepository(session)
        self._route_repo = RouteRepository(session)
        self._redis = redis_client
        self._cache_ttl = 1800  # 30 min — schedules are date-sensitive

    # ── Cache helpers ────────────────────────────────────────

    def _cache_key(self, prefix: str, *parts) -> str:
        return f"gtfs:{prefix}:{':'.join(str(p) for p in parts)}"

    def _get_cached(self, key: str) -> Optional[str]:
        if self._redis:
            try:
                return self._redis.get(key)
            except Exception:
                logger.warning("Redis get failed for key %s", key)
        return None

    def _set_cached(self, key: str, value: str, ttl: int | None = None) -> None:
        if self._redis:
            try:
                self._redis.setex(key, ttl or self._cache_ttl, value)
            except Exception:
                logger.warning("Redis set failed for key %s", key)

    # ── Date helpers ─────────────────────────────────────────

    @staticmethod
    def _parse_date(date_str: str | None) -> tuple[str, int]:
        """
        Parse a date string (YYYY-MM-DD or YYYYMMDD) and return
        (YYYYMMDD, weekday_index) where weekday_index = Python weekday().
        """
        if date_str is None:
            d = date.today()
        elif "-" in date_str:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
        else:
            d = datetime.strptime(date_str, "%Y%m%d").date()
        return d.strftime("%Y%m%d"), d.weekday()

    # ── Public API ───────────────────────────────────────────

    def get_trip_stop_times(self, trip_id: str) -> list[StopTime]:
        """Ordered stop times for a single trip."""
        rows = self._trip_repo.get_stop_times(trip_id)
        return [StopTime.model_validate(r) for r in rows]

    def get_schedule_for_route(
        self, route_id: int, date_str: str | None = None
    ) -> dict:
        """
        Full schedule for a route on a given date.

        Returns the route info plus a list of trips with their stop times.
        """
        date_fmt, weekday = self._parse_date(date_str)
        cache_key = self._cache_key("schedule", route_id, date_fmt)
        cached = self._get_cached(cache_key)
        if cached:
            return json.loads(cached)

        route_row = self._route_repo.get_by_id(route_id)
        if route_row is None:
            return {"error": "Route not found"}

        trip_rows = self._trip_repo.find_by_route_and_date(
            route_id, date_fmt, weekday
        )

        trips = []
        for trip_row in trip_rows:
            st_rows = self._trip_repo.get_stop_times(trip_row.trip_id)
            trips.append({
                "trip": Trip.model_validate(trip_row).model_dump(),
                "stop_times": [
                    StopTime.model_validate(st).model_dump() for st in st_rows
                ],
            })

        # Sort trips by first departure time
        trips.sort(
            key=lambda t: t["stop_times"][0]["departure_time"]
            if t["stop_times"]
            else "99:99:99"
        )

        result = {
            "route": Route.model_validate(route_row).model_dump(),
            "date": date_fmt,
            "trips": trips,
        }

        self._set_cached(cache_key, json.dumps(result))
        return result

    def get_arrivals_at_stop(
        self,
        stop_id: int,
        date_str: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
    ) -> list[StopArrival]:
        """
        Get all scheduled arrivals at a stop on a given date,
        optionally within a time window (HH:MM:SS format).
        """
        date_fmt, weekday = self._parse_date(date_str)

        cache_key = self._cache_key(
            "arrivals", stop_id, date_fmt,
            start_time or "any", end_time or "any",
        )
        cached = self._get_cached(cache_key)
        if cached:
            return [StopArrival.model_validate(a) for a in json.loads(cached)]

        rows = self._trip_repo.find_arrivals_at_stop(
            stop_id, date_fmt, weekday,
            start_time=start_time, end_time=end_time,
        )

        arrivals = [StopArrival.model_validate(r) for r in rows]

        self._set_cached(
            cache_key,
            json.dumps([a.model_dump() for a in arrivals]),
        )
        return arrivals
