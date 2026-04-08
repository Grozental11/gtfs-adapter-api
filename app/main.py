"""
FastAPI application factory.

Creates the app, registers routers, and sets up middleware/events.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import create_all_tables

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan — runs on startup and shutdown.

    On startup: ensure DB tables exist (idempotent).
    """
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.app_log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logger.info("🚌 GTFS Adapter API starting up")

    # Ensure tables exist (no-op if DB already populated by the loader)
    try:
        create_all_tables()
    except Exception as e:
        logger.warning("Could not create tables: %s", e)

    yield

    logger.info("🛑 GTFS Adapter API shutting down")


def create_app() -> FastAPI:
    """Build and return the FastAPI application instance."""
    settings = get_settings()

    app = FastAPI(
        title="GTFS Adapter API",
        description=(
            "Internal adapter service for Israel MOT GTFS public-transportation data. "
            "Provides REST endpoints for bus stops, routes, and schedules."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # ── CORS (internal service — allow all for now) ──────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Register routers ─────────────────────────────────────
    from app.routers import health, stops, routes, schedules

    app.include_router(health.router)
    app.include_router(stops.router)
    app.include_router(routes.router)
    app.include_router(schedules.router)

    return app


# Module-level app instance for uvicorn
app = create_app()
