"""
Repository for Stop data access.
"""

from __future__ import annotations

from sqlalchemy import select, or_

from app.models.db import StopRow
from app.repositories.base import BaseRepository


class StopRepository(BaseRepository[StopRow]):
    model_class = StopRow

    def find_by_code(self, stop_code: str) -> StopRow | None:
        """Find a stop by its public-facing stop_code."""
        stmt = select(StopRow).where(StopRow.stop_code == stop_code)
        return self._session.scalar(stmt)

    def find_by_name(self, query: str, *, limit: int = 50) -> list[StopRow]:
        """
        Case-insensitive substring search on stop_name.
        Works for both Hebrew and Latin text.
        """
        stmt = (
            select(StopRow)
            .where(StopRow.stop_name.ilike(f"%{query}%"))
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def find_by_location(
        self,
        lat: float,
        lon: float,
        radius_km: float = 0.5,
        *,
        limit: int = 100,
    ) -> list[tuple[StopRow, float]]:
        """
        Find stops within ``radius_km`` of (lat, lon).

        Uses a bounding-box pre-filter for performance, then refines
        with Haversine in Python.

        Returns list of (StopRow, distance_km) sorted by distance.
        """
        # Rough bounding box (1 degree ≈ 111 km)
        delta = radius_km / 111.0
        lat_min, lat_max = lat - delta, lat + delta
        lon_min, lon_max = lon - delta, lon + delta

        stmt = select(StopRow).where(
            StopRow.stop_lat.between(lat_min, lat_max),
            StopRow.stop_lon.between(lon_min, lon_max),
        )
        candidates = self._session.scalars(stmt).all()

        # Refine with exact haversine
        results: list[tuple[StopRow, float]] = []
        for stop in candidates:
            dist = self.haversine_km(lat, lon, stop.stop_lat, stop.stop_lon)
            if dist <= radius_km:
                results.append((stop, round(dist, 4)))

        results.sort(key=lambda x: x[1])
        return results[:limit]

    def search(
        self,
        *,
        query: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
        radius_km: float = 0.5,
        limit: int = 50,
        offset: int = 0,
    ) -> list[StopRow]:
        """Combined text + optional geo search."""
        stmt = select(StopRow)

        if query:
            stmt = stmt.where(
                or_(
                    StopRow.stop_name.ilike(f"%{query}%"),
                    StopRow.stop_code == query,
                )
            )

        if lat is not None and lon is not None:
            delta = radius_km / 111.0
            stmt = stmt.where(
                StopRow.stop_lat.between(lat - delta, lat + delta),
                StopRow.stop_lon.between(lon - delta, lon + delta),
            )

        stmt = stmt.limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())
