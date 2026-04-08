"""
CLI entrypoint for GTFS data management.

Usage:
    python -m app.loader.cli refresh   — Download + ingest fresh GTFS data
    python -m app.loader.cli status    — Show current dataset info
"""

from __future__ import annotations

import logging
import sys

from app.config import get_settings
from app.loader.downloader import GTFSDownloader
from app.loader.ingester import GTFSIngester

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def cmd_refresh():
    """Download fresh GTFS data and ingest it into the database."""
    settings = get_settings()

    logger.info("═" * 50)
    logger.info("  GTFS Data Refresh — Starting")
    logger.info("═" * 50)

    # Step 1: Download
    downloader = GTFSDownloader(settings)
    data_dir = downloader.download_and_extract()

    # Step 2: Ingest
    ingester = GTFSIngester(settings)
    db_path = ingester.ingest(data_dir)

    logger.info("═" * 50)
    logger.info("  ✅ Refresh complete — DB at %s", db_path)
    logger.info("═" * 50)


def cmd_status():
    """Show current dataset status."""
    import os
    from app.database import get_db_context
    from app.models.db import DatasetMeta

    settings = get_settings()
    db_path = settings.database_path

    if not os.path.exists(db_path):
        print(f"❌ No database found at {db_path}")
        return

    size_mb = os.path.getsize(db_path) / 1e6
    print(f"📂 Database: {db_path} ({size_mb:.1f} MB)")

    with get_db_context() as session:
        for key in ["last_updated", "total_trips", "total_stop_times",
                     "calendar_start", "calendar_end"]:
            row = session.get(DatasetMeta, key)
            if row:
                print(f"   {key}: {row.value}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python -m app.loader.cli <command>")
        print("Commands: refresh, status")
        sys.exit(1)

    command = sys.argv[1].lower()
    commands = {
        "refresh": cmd_refresh,
        "status": cmd_status,
    }

    if command not in commands:
        print(f"Unknown command: {command}")
        print(f"Available: {', '.join(commands)}")
        sys.exit(1)

    commands[command]()


if __name__ == "__main__":
    main()
