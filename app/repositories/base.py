"""
Abstract base repository providing generic CRUD operations.

All concrete repositories inherit from this and add domain-specific queries.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import Generic, TypeVar, Type

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.db import Base

T = TypeVar("T", bound=Base)


class BaseRepository(ABC, Generic[T]):
    """
    Generic repository with common data-access methods.

    Subclasses must set ``model_class`` to their SQLAlchemy ORM class.
    """

    model_class: Type[T]

    def __init__(self, session: Session) -> None:
        self._session = session

    # ── Generic CRUD ─────────────────────────────────────────

    def get_by_id(self, pk) -> T | None:
        """Fetch a single row by primary key."""
        return self._session.get(self.model_class, pk)

    def get_all(self, *, limit: int = 50, offset: int = 0) -> list[T]:
        """Return a paginated list of rows."""
        stmt = select(self.model_class).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def count(self) -> int:
        """Total row count for the table."""
        stmt = select(func.count()).select_from(self.model_class)
        return self._session.scalar(stmt) or 0

    # ── Helpers ──────────────────────────────────────────────

    @staticmethod
    def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        Calculate the great-circle distance in km between two points
        on earth (given in decimal degrees).
        """
        R = 6371.0  # Earth radius in km
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(math.radians(lat1))
            * math.cos(math.radians(lat2))
            * math.sin(dlon / 2) ** 2
        )
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
