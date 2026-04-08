"""
Repository for Route data access.
"""

from __future__ import annotations

from sqlalchemy import select, distinct

from app.models.db import RouteRow, TripRow, StopTimeRow
from app.repositories.base import BaseRepository


class RouteRepository(BaseRepository[RouteRow]):
    model_class = RouteRow

    def find_by_short_name(self, name: str, *, limit: int = 50) -> list[RouteRow]:
        """Find routes by line number / short name (e.g. '5', '480')."""
        stmt = (
            select(RouteRow)
            .where(RouteRow.route_short_name.ilike(f"%{name}%"))
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def find_by_agency(self, agency_id: str, *, limit: int = 200) -> list[RouteRow]:
        """All routes operated by a given agency."""
        stmt = (
            select(RouteRow)
            .where(RouteRow.agency_id == agency_id)
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def find_by_stop(self, stop_id: int) -> list[RouteRow]:
        """
        All distinct routes that serve a given stop.

        Joins stop_times → trips → routes.
        """
        # Sub-select: route_ids from trips that have stop_times at this stop
        route_ids_subq = (
            select(distinct(TripRow.route_id))
            .join(StopTimeRow, StopTimeRow.trip_id == TripRow.trip_id)
            .where(StopTimeRow.stop_id == stop_id)
            .subquery()
        )
        stmt = select(RouteRow).where(RouteRow.route_id.in_(select(route_ids_subq)))
        return list(self._session.scalars(stmt).all())

    def search(
        self,
        *,
        query: str | None = None,
        agency_id: str | None = None,
        route_type: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[RouteRow]:
        """Multi-filter search across routes."""
        stmt = select(RouteRow)

        if query:
            stmt = stmt.where(
                RouteRow.route_short_name.ilike(f"%{query}%")
                | RouteRow.route_long_name.ilike(f"%{query}%")
            )
        if agency_id:
            stmt = stmt.where(RouteRow.agency_id == agency_id)
        if route_type is not None:
            stmt = stmt.where(RouteRow.route_type == route_type)

        stmt = stmt.limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def get_route_stops(self, route_id: int) -> list[dict]:
        """
        Get the ordered list of stops for a route.

        Picks the first trip of the route and returns its stop_times
        joined with stop info. Returns dicts with stop + sequence info.
        """
        from app.models.db import StopRow

        # Find one trip for this route
        trip_subq = (
            select(TripRow.trip_id)
            .where(TripRow.route_id == route_id)
            .limit(1)
            .subquery()
        )

        stmt = (
            select(StopTimeRow, StopRow)
            .join(StopRow, StopRow.stop_id == StopTimeRow.stop_id)
            .where(StopTimeRow.trip_id.in_(select(trip_subq)))
            .order_by(StopTimeRow.stop_sequence)
        )

        results = self._session.execute(stmt).all()
        return [
            {
                "stop_sequence": st.stop_sequence,
                "stop_id": stop.stop_id,
                "stop_name": stop.stop_name,
                "stop_lat": stop.stop_lat,
                "stop_lon": stop.stop_lon,
                "arrival_time": st.arrival_time,
                "departure_time": st.departure_time,
            }
            for st, stop in results
        ]
