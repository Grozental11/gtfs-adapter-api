"""
Repository for Trip and Schedule data access.
"""

from __future__ import annotations

from sqlalchemy import select, and_, or_

from app.models.db import (
    TripRow,
    StopTimeRow,
    CalendarRow,
    CalendarDateRow,
)
from app.repositories.base import BaseRepository


class TripRepository(BaseRepository[TripRow]):
    model_class = TripRow

    # ── Calendar helpers ─────────────────────────────────────

    def _active_service_ids(self, date_str: str, weekday_index: int) -> list[str]:
        """
        Return service_ids that are active on the given date.

        ``weekday_index`` — 0=Monday … 6=Sunday (Python's weekday()).
        Israel GTFS uses Sunday=first day, mapping:
          Python weekday: Mon=0 Tue=1 Wed=2 Thu=3 Fri=4 Sat=5 Sun=6
          GTFS columns:   monday tuesday wednesday thursday friday saturday sunday
        """
        day_columns = [
            CalendarRow.monday,
            CalendarRow.tuesday,
            CalendarRow.wednesday,
            CalendarRow.thursday,
            CalendarRow.friday,
            CalendarRow.saturday,
            CalendarRow.sunday,
        ]

        # 1. Regular calendar: service active on this weekday within date range
        day_col = day_columns[weekday_index]
        regular_stmt = (
            select(CalendarRow.service_id)
            .where(
                day_col == 1,
                CalendarRow.start_date <= date_str,
                CalendarRow.end_date >= date_str,
            )
        )
        regular_ids = set(self._session.scalars(regular_stmt).all())

        # 2. calendar_dates: additions
        added_stmt = (
            select(CalendarDateRow.service_id)
            .where(
                CalendarDateRow.date == date_str,
                CalendarDateRow.exception_type == 1,
            )
        )
        added_ids = set(self._session.scalars(added_stmt).all())

        # 3. calendar_dates: removals
        removed_stmt = (
            select(CalendarDateRow.service_id)
            .where(
                CalendarDateRow.date == date_str,
                CalendarDateRow.exception_type == 2,
            )
        )
        removed_ids = set(self._session.scalars(removed_stmt).all())

        return list((regular_ids | added_ids) - removed_ids)

    # ── Trip queries ─────────────────────────────────────────

    def find_by_route_and_date(
        self, route_id: int, date_str: str, weekday_index: int
    ) -> list[TripRow]:
        """All trips for a route that are active on the given date."""
        service_ids = self._active_service_ids(date_str, weekday_index)
        if not service_ids:
            return []

        stmt = (
            select(TripRow)
            .where(
                TripRow.route_id == route_id,
                TripRow.service_id.in_(service_ids),
            )
        )
        return list(self._session.scalars(stmt).all())

    def get_stop_times(self, trip_id: str) -> list[StopTimeRow]:
        """Ordered stop times for a single trip."""
        stmt = (
            select(StopTimeRow)
            .where(StopTimeRow.trip_id == trip_id)
            .order_by(StopTimeRow.stop_sequence)
        )
        return list(self._session.scalars(stmt).all())

    def find_arrivals_at_stop(
        self,
        stop_id: int,
        date_str: str,
        weekday_index: int,
        start_time: str | None = None,
        end_time: str | None = None,
    ) -> list[dict]:
        """
        Find all trip arrivals at a given stop on a date,
        optionally filtered to a time window.

        Returns dicts with trip, route, and timing info.
        """
        from app.models.db import RouteRow

        service_ids = self._active_service_ids(date_str, weekday_index)
        if not service_ids:
            return []

        stmt = (
            select(StopTimeRow, TripRow, RouteRow)
            .join(TripRow, TripRow.trip_id == StopTimeRow.trip_id)
            .join(RouteRow, RouteRow.route_id == TripRow.route_id)
            .where(
                StopTimeRow.stop_id == stop_id,
                TripRow.service_id.in_(service_ids),
            )
        )

        if start_time:
            stmt = stmt.where(StopTimeRow.arrival_time >= start_time)
        if end_time:
            stmt = stmt.where(StopTimeRow.arrival_time <= end_time)

        stmt = stmt.order_by(StopTimeRow.arrival_time)

        results = self._session.execute(stmt).all()
        return [
            {
                "trip_id": st.trip_id,
                "route_id": route.route_id,
                "route_short_name": route.route_short_name,
                "route_long_name": route.route_long_name,
                "trip_headsign": trip.trip_headsign,
                "arrival_time": st.arrival_time,
                "departure_time": st.departure_time,
                "stop_sequence": st.stop_sequence,
            }
            for st, trip, route in results
        ]
