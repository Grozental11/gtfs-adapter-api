"""
Service layer for Route operations.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models.domain import Route
from app.repositories.route_repository import RouteRepository

logger = logging.getLogger(__name__)


class RouteService:
    """Business logic for route-related queries."""

    def __init__(self, session: Session, redis_client=None) -> None:
        self._repo = RouteRepository(session)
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

    def get_route(self, route_id: int) -> Route | None:
        """Get a single route by ID."""
        cache_key = self._cache_key("route", route_id)
        cached = self._get_cached(cache_key)
        if cached:
            return Route.model_validate_json(cached)

        row = self._repo.get_by_id(route_id)
        if row is None:
            return None

        route = Route.model_validate(row)
        self._set_cached(cache_key, route.model_dump_json())
        return route

    def search_routes(
        self,
        *,
        query: str | None = None,
        agency_id: str | None = None,
        route_type: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Route]:
        """Multi-filter search across routes."""
        rows = self._repo.search(
            query=query, agency_id=agency_id,
            route_type=route_type, limit=limit, offset=offset,
        )
        return [Route.model_validate(r) for r in rows]

    def get_routes_for_stop(self, stop_id: int) -> list[Route]:
        """All routes serving a given stop."""
        cache_key = self._cache_key("routes_for_stop", stop_id)
        cached = self._get_cached(cache_key)
        if cached:
            return [Route.model_validate(r) for r in json.loads(cached)]

        rows = self._repo.find_by_stop(stop_id)
        routes = [Route.model_validate(r) for r in rows]

        self._set_cached(cache_key, json.dumps([r.model_dump() for r in routes]))
        return routes

    def get_route_stops(self, route_id: int) -> list[dict]:
        """Ordered stops for a route (uses first trip as representative)."""
        cache_key = self._cache_key("route_stops", route_id)
        cached = self._get_cached(cache_key)
        if cached:
            return json.loads(cached)

        stops = self._repo.get_route_stops(route_id)
        self._set_cached(cache_key, json.dumps(stops))
        return stops

    def count(self) -> int:
        """Total number of routes in the database."""
        return self._repo.count()
