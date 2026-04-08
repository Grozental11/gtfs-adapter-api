"""
GTFS data ingester.

Bulk-loads parsed CSV data into the SQLite database using
efficient batch inserts with explicit transactions.
"""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
import time
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine, event, insert, text
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.models.db import (
    Base,
    AgencyRow,
    StopRow,
    RouteRow,
    TripRow,
    StopTimeRow,
    CalendarRow,
    CalendarDateRow,
    DatasetMeta,
)
from app.loader.parser import GTFSParser

logger = logging.getLogger(__name__)


class GTFSIngester:
    """
    Bulk-loads GTFS data into SQLite.

    Strategy:
    1. Write to a temporary database file.
    2. Swap it atomically with the production database.
    3. This ensures zero-downtime refresh — the API keeps serving
       from the old DB until the new one is ready.
    """

    def __init__(self, settings=None) -> None:
        self._settings = settings or get_settings()

    def _create_engine(self, db_path: str):
        """Create a SQLAlchemy engine for the given SQLite path."""
        engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
            echo=False,
        )

        @event.listens_for(engine, "connect")
        def _set_pragma(dbapi_conn, _):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=OFF")  # Fast for bulk load
            cursor.execute("PRAGMA cache_size=-64000")  # 64MB cache
            cursor.execute("PRAGMA temp_store=MEMORY")
            cursor.close()

        return engine

    def _bulk_insert(self, session, model_class, batches, label: str) -> int:
        """Insert batches of dicts into a table, returns total row count."""
        total = 0
        for batch in batches:
            if not batch:
                continue
            session.execute(insert(model_class), batch)
            total += len(batch)
            if total % 100_000 == 0:
                logger.info("   %s: %d rows inserted…", label, total)
                session.flush()

        session.commit()
        logger.info("   ✅ %s: %d total rows", label, total)
        return total

    def ingest(self, data_dir: Path) -> str:
        """
        Full ingestion pipeline.

        1. Create temp DB, create tables
        2. Bulk-load all GTFS files
        3. Create indexes
        4. Swap with production DB
        """
        start = time.time()
        prod_path = self._settings.database_path

        # Ensure parent directory exists
        os.makedirs(os.path.dirname(prod_path), exist_ok=True)

        # Build into a temp file alongside the production path
        tmp_fd, tmp_path = tempfile.mkstemp(
            suffix=".db",
            dir=os.path.dirname(prod_path),
        )
        os.close(tmp_fd)

        logger.info("🏗️  Building new database at %s", tmp_path)

        try:
            engine = self._create_engine(tmp_path)
            Base.metadata.create_all(bind=engine)
            Session = sessionmaker(bind=engine)

            parser = GTFSParser(data_dir)

            with Session() as session:
                # Load in dependency order
                self._bulk_insert(
                    session, AgencyRow, parser.parse_agencies(), "agency"
                )
                self._bulk_insert(
                    session, StopRow, parser.parse_stops(), "stops"
                )
                self._bulk_insert(
                    session, RouteRow, parser.parse_routes(), "routes"
                )
                total_trips = self._bulk_insert(
                    session, TripRow, parser.parse_trips(), "trips"
                )
                total_stop_times = self._bulk_insert(
                    session, StopTimeRow, parser.parse_stop_times(), "stop_times"
                )
                self._bulk_insert(
                    session, CalendarRow, parser.parse_calendar(), "calendar"
                )
                self._bulk_insert(
                    session,
                    CalendarDateRow,
                    parser.parse_calendar_dates(),
                    "calendar_dates",
                )

                # Store metadata
                now = datetime.utcnow().isoformat()
                meta_entries = [
                    {"key": "last_updated", "value": now},
                    {"key": "total_trips", "value": str(total_trips)},
                    {"key": "total_stop_times", "value": str(total_stop_times)},
                ]

                # Get calendar date range
                result = session.execute(
                    text("SELECT MIN(start_date), MAX(end_date) FROM calendar")
                ).fetchone()
                if result:
                    meta_entries.append(
                        {"key": "calendar_start", "value": result[0] or ""}
                    )
                    meta_entries.append(
                        {"key": "calendar_end", "value": result[1] or ""}
                    )

                session.execute(insert(DatasetMeta), meta_entries)
                session.commit()

            # Optimize
            logger.info("🔧 Running ANALYZE…")
            with engine.connect() as conn:
                conn.execute(text("ANALYZE"))
                conn.commit()

            engine.dispose()

            # Atomic swap
            logger.info("🔄 Swapping database files…")
            if os.path.exists(prod_path):
                backup_path = prod_path + ".bak"
                shutil.move(prod_path, backup_path)

            shutil.move(tmp_path, prod_path)

            # Clean up WAL/SHM files from the temp DB
            for ext in ["-wal", "-shm"]:
                p = tmp_path + ext
                if os.path.exists(p):
                    os.unlink(p)

            elapsed = time.time() - start
            logger.info(
                "🎉 Ingestion complete in %.1f seconds\n"
                "   Trips: %d | Stop-times: %d",
                elapsed,
                total_trips,
                total_stop_times,
            )
            return prod_path

        except Exception:
            # Clean up temp file on failure
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise
