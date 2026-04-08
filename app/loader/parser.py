"""
GTFS CSV parser.

Parses the extracted GTFS text files into dictionaries suitable
for bulk insertion into the database.
"""

from __future__ import annotations

import csv
import logging
from collections.abc import Generator
from pathlib import Path

logger = logging.getLogger(__name__)

# Fields we actually read from each GTFS file
AGENCY_FIELDS = [
    "agency_id", "agency_name", "agency_url", "agency_timezone", "agency_lang"
]
STOP_FIELDS = [
    "stop_id", "stop_code", "stop_name", "stop_desc",
    "stop_lat", "stop_lon", "location_type", "parent_station", "zone_id",
]
ROUTE_FIELDS = [
    "route_id", "agency_id", "route_short_name", "route_long_name",
    "route_desc", "route_type", "route_color", "route_text_color",
]
TRIP_FIELDS = [
    "trip_id", "route_id", "service_id",
    "trip_headsign", "direction_id", "shape_id",
]
STOP_TIME_FIELDS = [
    "trip_id", "arrival_time", "departure_time",
    "stop_id", "stop_sequence", "pickup_type", "drop_off_type",
]
CALENDAR_FIELDS = [
    "service_id", "sunday", "monday", "tuesday", "wednesday",
    "thursday", "friday", "saturday", "start_date", "end_date",
]
CALENDAR_DATE_FIELDS = [
    "service_id", "date", "exception_type",
]


class GTFSParser:
    """
    Streaming parser for GTFS CSV files.

    Yields batches of row-dicts for memory-efficient ingestion.
    """

    def __init__(self, data_dir: Path, batch_size: int = 10_000) -> None:
        self._dir = data_dir
        self._batch_size = batch_size

    def _parse_file(
        self, filename: str, fields: list[str]
    ) -> Generator[list[dict], None, None]:
        """
        Parse a single CSV file, yielding batches of dicts.

        Only reads the columns listed in ``fields``.
        Missing columns are filled with empty strings.
        """
        filepath = self._dir / filename
        if not filepath.exists():
            logger.warning("File not found: %s — skipping", filepath)
            return

        logger.info("📄 Parsing %s …", filename)
        batch: list[dict] = []
        row_count = 0

        with open(filepath, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                record = {field: row.get(field, "").strip() for field in fields}
                batch.append(record)
                row_count += 1

                if len(batch) >= self._batch_size:
                    yield batch
                    batch = []

        if batch:
            yield batch

        logger.info("   → %s: %d rows", filename, row_count)

    # ── Public API — one method per GTFS file ────────────────

    def parse_agencies(self) -> Generator[list[dict], None, None]:
        yield from self._parse_file("agency.txt", AGENCY_FIELDS)

    def parse_stops(self) -> Generator[list[dict], None, None]:
        yield from self._parse_file("stops.txt", STOP_FIELDS)

    def parse_routes(self) -> Generator[list[dict], None, None]:
        yield from self._parse_file("routes.txt", ROUTE_FIELDS)

    def parse_trips(self) -> Generator[list[dict], None, None]:
        yield from self._parse_file("trips.txt", TRIP_FIELDS)

    def parse_stop_times(self) -> Generator[list[dict], None, None]:
        yield from self._parse_file("stop_times.txt", STOP_TIME_FIELDS)

    def parse_calendar(self) -> Generator[list[dict], None, None]:
        yield from self._parse_file("calendar.txt", CALENDAR_FIELDS)

    def parse_calendar_dates(self) -> Generator[list[dict], None, None]:
        yield from self._parse_file("calendar_dates.txt", CALENDAR_DATE_FIELDS)
