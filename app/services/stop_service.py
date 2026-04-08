"""
Service layer for Stop operations.

Orchestrates repository calls, applies caching, and maps ORM rows to domain models.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models.domain import Stop, StopWithDistance
from app.repositories.stop_repository import StopRepository

logger = logging.getLogger(__name__)


class StopService:
    """Business logic for stop-related queries."""

    def __init__(self, session: Session, redis_client=None) -> None:
        self._repo = StopRepository(session)
        self._redis = redis_client
        self._cache_ttl = 3600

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

    def _set_cached(self, key: str, value: str) -> None:
        if self._redis:
            try:
                self._redis.setex(key, self._cache_ttl, value)
            except Exception:
                logger.warning("Redis set failed for key %s", key)

    # ── Public API ───────────────────────────────────────────

    def get_stop(self, stop_id: int) -> Stop | None:
        """Get a single stop by ID."""
        cache_key = self._cache_key("stop", stop_id)
        cached = self._get_cached(cache_key)
        if cached:
            return Stop.model_validate_json(cached)

        row = self._repo.get_by_id(stop_id)
        if row is None:
            return None

        stop = Stop.model_validate(row)
        self._set_cached(cache_key, stop.model_dump_json())
        return stop

    def get_stop_by_code(self, stop_code: str) -> Stop | None:
        """Get a single stop by its public stop_code."""
        row = self._repo.find_by_code(stop_code)
        return Stop.model_validate(row) if row else None

    def search_stops(
        self,
        *,
        query: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
        radius_km: float = 0.5,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Stop]:
        """Combined text + optional geo search for stops."""
        rows = self._repo.search(
            query=query, lat=lat, lon=lon,
            radius_km=radius_km, limit=limit, offset=offset,
        )
        return [Stop.model_validate(r) for r in rows]

    def get_stops_nearby(
        self,
        lat: float,
        lon: float,
        radius_km: float = 0.5,
        *,
        limit: int = 50,
    ) -> list[StopWithDistance]:
        """Get stops near coordinates, enriched with distance."""
        cache_key = self._cache_key(
            "nearby", f"{lat:.4f}", f"{lon:.4f}", f"{radius_km:.2f}"
        )
        cached = self._get_cached(cache_key)
        if cached:
            return [StopWithDistance.model_validate(s) for s in json.loads(cached)]

        results = self._repo.find_by_location(lat, lon, radius_km, limit=limit)
        stops = [
            StopWithDistance(
                **Stop.model_validate(row).model_dump(),
                distance_km=dist,
            )
            for row, dist in results
        ]

        self._set_cached(cache_key, json.dumps([s.model_dump() for s in stops]))
        return stops

    def count(self) -> int:
        """Total number of stops in the database."""
        return self._repo.count()
