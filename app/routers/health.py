"""
Health-check and dataset info endpoints.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.db import DatasetMeta, AgencyRow
from app.models.domain import Agency, DatasetInfo
from app.services.stop_service import StopService
from app.services.route_service import RouteService

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Health check")
def health_check(db: Session = Depends(get_db)):
    """Liveness probe — returns OK if the API and database are reachable."""
    try:
        meta = db.get(DatasetMeta, "last_updated")
        return {
            "status": "healthy",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data_loaded": meta is not None,
            "last_updated": meta.value if meta else None,
        }
    except Exception as e:
        logger.error("Health check failed: %s", e)
        return {"status": "unhealthy", "error": str(e)}


@router.get(
    "/api/v1/info",
    response_model=DatasetInfo,
    summary="Dataset metadata",
)
def dataset_info(db: Session = Depends(get_db)):
    """Returns metadata about the loaded GTFS dataset."""
    stop_svc = StopService(db)
    route_svc = RouteService(db)

    # Fetch meta values
    def _meta(key: str) -> str:
        row = db.get(DatasetMeta, key)
        return row.value if row else ""

    # Agencies
    agencies = [
        Agency.model_validate(a)
        for a in db.query(AgencyRow).all()
    ]

    return DatasetInfo(
        last_updated=_meta("last_updated"),
        agencies=agencies,
        total_stops=stop_svc.count(),
        total_routes=route_svc.count(),
        total_trips=int(_meta("total_trips") or 0),
        total_stop_times=int(_meta("total_stop_times") or 0),
        calendar_start=_meta("calendar_start"),
        calendar_end=_meta("calendar_end"),
    )
