"""
Shared test fixtures.

Provides an in-memory SQLite database pre-loaded with realistic
sample GTFS data that mimics Israel MOT structure.
"""

from __future__ import annotations

import os
import tempfile

import pytest
from sqlalchemy import create_engine, event, insert
from sqlalchemy.orm import Session, sessionmaker
from fastapi.testclient import TestClient

# ── Create a temp DB file visible to all connections ─────────
_test_db_fd, _test_db_path = tempfile.mkstemp(suffix=".db")
os.close(_test_db_fd)

# ── Override settings BEFORE any app import ──────────────────
os.environ["DATABASE_PATH"] = _test_db_path
os.environ["REDIS_URL"] = "redis://localhost:6379/0"
os.environ["GTFS_URL"] = "https://example.com/fake.zip"
os.environ["GTFS_DATA_DIR"] = "/tmp/gtfs_test"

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


# ── Sample data ──────────────────────────────────────────────

SAMPLE_AGENCIES = [
    {
        "agency_id": "3",
        "agency_name": "אגד",
        "agency_url": "https://www.egged.co.il",
        "agency_timezone": "Asia/Jerusalem",
        "agency_lang": "he",
    },
    {
        "agency_id": "5",
        "agency_name": "דן",
        "agency_url": "https://www.dan.co.il",
        "agency_timezone": "Asia/Jerusalem",
        "agency_lang": "he",
    },
]

# Stops near Tel Aviv center (Rothschild / Dizengoff area)
SAMPLE_STOPS = [
    {
        "stop_id": 1001,
        "stop_code": "21001",
        "stop_name": "רוטשילד/הרצל",
        "stop_desc": "תל אביב - יפו",
        "stop_lat": 32.0636,
        "stop_lon": 34.7708,
        "location_type": 0,
        "parent_station": "",
        "zone_id": "1",
    },
    {
        "stop_id": 1002,
        "stop_code": "21002",
        "stop_name": "דיזנגוף/ז'בוטינסקי",
        "stop_desc": "תל אביב - יפו",
        "stop_lat": 32.0780,
        "stop_lon": 34.7740,
        "location_type": 0,
        "parent_station": "",
        "zone_id": "1",
    },
    {
        "stop_id": 1003,
        "stop_code": "21003",
        "stop_name": "אלנבי/קינג ג'ורג'",
        "stop_desc": "תל אביב - יפו",
        "stop_lat": 32.0700,
        "stop_lon": 34.7720,
        "location_type": 0,
        "parent_station": "",
        "zone_id": "1",
    },
    {
        "stop_id": 2001,
        "stop_code": "32001",
        "stop_name": "תחנה מרכזית ירושלים",
        "stop_desc": "ירושלים",
        "stop_lat": 31.7890,
        "stop_lon": 35.2030,
        "location_type": 1,
        "parent_station": "",
        "zone_id": "2",
    },
    {
        "stop_id": 2002,
        "stop_code": "32002",
        "stop_name": "הכותל המערבי",
        "stop_desc": "ירושלים",
        "stop_lat": 31.7767,
        "stop_lon": 35.2345,
        "location_type": 0,
        "parent_station": "",
        "zone_id": "2",
    },
]

SAMPLE_ROUTES = [
    {
        "route_id": 100,
        "agency_id": "5",
        "route_short_name": "5",
        "route_long_name": "רוטשילד - דיזנגוף",
        "route_desc": "קו 5 תל אביב",
        "route_type": 3,
        "route_color": "FF0000",
        "route_text_color": "FFFFFF",
    },
    {
        "route_id": 200,
        "agency_id": "3",
        "route_short_name": "480",
        "route_long_name": "תל אביב - ירושלים",
        "route_desc": "קו בינעירוני",
        "route_type": 3,
        "route_color": "00FF00",
        "route_text_color": "000000",
    },
    {
        "route_id": 300,
        "agency_id": "5",
        "route_short_name": "25",
        "route_long_name": "בן יהודה - אלנבי",
        "route_desc": "קו 25 תל אביב",
        "route_type": 3,
        "route_color": "",
        "route_text_color": "",
    },
]

SAMPLE_CALENDAR = [
    {
        "service_id": "weekday_svc",
        "sunday": 1,
        "monday": 1,
        "tuesday": 1,
        "wednesday": 1,
        "thursday": 1,
        "friday": 0,
        "saturday": 0,
        "start_date": "20260101",
        "end_date": "20261231",
    },
    {
        "service_id": "friday_svc",
        "sunday": 0,
        "monday": 0,
        "tuesday": 0,
        "wednesday": 0,
        "thursday": 0,
        "friday": 1,
        "saturday": 0,
        "start_date": "20260101",
        "end_date": "20261231",
    },
    {
        "service_id": "shabbat_svc",
        "sunday": 0,
        "monday": 0,
        "tuesday": 0,
        "wednesday": 0,
        "thursday": 0,
        "friday": 0,
        "saturday": 1,
        "start_date": "20260101",
        "end_date": "20261231",
    },
]

SAMPLE_CALENDAR_DATES = [
    # Holiday removal: weekday service cancelled on a Wednesday
    {
        "service_id": "weekday_svc",
        "date": "20260408",
        "exception_type": 2,
    },
    # Holiday addition: special service added on a Saturday
    {
        "service_id": "holiday_special",
        "date": "20260411",
        "exception_type": 1,
    },
]

SAMPLE_TRIPS = [
    # Route 5 — weekday trips
    {
        "trip_id": "trip_5_morning",
        "route_id": 100,
        "service_id": "weekday_svc",
        "trip_headsign": "דיזנגוף",
        "direction_id": 0,
        "shape_id": "shape_5",
    },
    {
        "trip_id": "trip_5_noon",
        "route_id": 100,
        "service_id": "weekday_svc",
        "trip_headsign": "דיזנגוף",
        "direction_id": 0,
        "shape_id": "shape_5",
    },
    # Route 480 — weekday
    {
        "trip_id": "trip_480_morning",
        "route_id": 200,
        "service_id": "weekday_svc",
        "trip_headsign": "ירושלים",
        "direction_id": 0,
        "shape_id": "shape_480",
    },
    # Route 480 — Friday short service
    {
        "trip_id": "trip_480_friday",
        "route_id": 200,
        "service_id": "friday_svc",
        "trip_headsign": "ירושלים",
        "direction_id": 0,
        "shape_id": "shape_480",
    },
    # Route 25
    {
        "trip_id": "trip_25_morning",
        "route_id": 300,
        "service_id": "weekday_svc",
        "trip_headsign": "אלנבי",
        "direction_id": 0,
        "shape_id": "shape_25",
    },
]

SAMPLE_STOP_TIMES = [
    # trip_5_morning: 1001 → 1003 → 1002
    {"trip_id": "trip_5_morning", "stop_sequence": 1, "arrival_time": "07:00:00", "departure_time": "07:01:00", "stop_id": 1001, "pickup_type": 0, "drop_off_type": 0},
    {"trip_id": "trip_5_morning", "stop_sequence": 2, "arrival_time": "07:10:00", "departure_time": "07:11:00", "stop_id": 1003, "pickup_type": 0, "drop_off_type": 0},
    {"trip_id": "trip_5_morning", "stop_sequence": 3, "arrival_time": "07:20:00", "departure_time": "07:20:00", "stop_id": 1002, "pickup_type": 0, "drop_off_type": 0},
    # trip_5_noon: same route later
    {"trip_id": "trip_5_noon", "stop_sequence": 1, "arrival_time": "12:00:00", "departure_time": "12:01:00", "stop_id": 1001, "pickup_type": 0, "drop_off_type": 0},
    {"trip_id": "trip_5_noon", "stop_sequence": 2, "arrival_time": "12:10:00", "departure_time": "12:11:00", "stop_id": 1003, "pickup_type": 0, "drop_off_type": 0},
    {"trip_id": "trip_5_noon", "stop_sequence": 3, "arrival_time": "12:20:00", "departure_time": "12:20:00", "stop_id": 1002, "pickup_type": 0, "drop_off_type": 0},
    # trip_480_morning: 1001 → 2001 → 2002
    {"trip_id": "trip_480_morning", "stop_sequence": 1, "arrival_time": "06:30:00", "departure_time": "06:35:00", "stop_id": 1001, "pickup_type": 0, "drop_off_type": 0},
    {"trip_id": "trip_480_morning", "stop_sequence": 2, "arrival_time": "07:30:00", "departure_time": "07:32:00", "stop_id": 2001, "pickup_type": 0, "drop_off_type": 0},
    {"trip_id": "trip_480_morning", "stop_sequence": 3, "arrival_time": "07:45:00", "departure_time": "07:45:00", "stop_id": 2002, "pickup_type": 0, "drop_off_type": 0},
    # trip_480_friday
    {"trip_id": "trip_480_friday", "stop_sequence": 1, "arrival_time": "08:00:00", "departure_time": "08:05:00", "stop_id": 1001, "pickup_type": 0, "drop_off_type": 0},
    {"trip_id": "trip_480_friday", "stop_sequence": 2, "arrival_time": "09:00:00", "departure_time": "09:02:00", "stop_id": 2001, "pickup_type": 0, "drop_off_type": 0},
    # trip_25_morning: 1003 → 1001
    {"trip_id": "trip_25_morning", "stop_sequence": 1, "arrival_time": "08:00:00", "departure_time": "08:01:00", "stop_id": 1003, "pickup_type": 0, "drop_off_type": 0},
    {"trip_id": "trip_25_morning", "stop_sequence": 2, "arrival_time": "08:15:00", "departure_time": "08:15:00", "stop_id": 1001, "pickup_type": 0, "drop_off_type": 0},
]

SAMPLE_META = [
    {"key": "last_updated", "value": "2026-04-01T00:00:00"},
    {"key": "total_trips", "value": "5"},
    {"key": "total_stop_times", "value": "13"},
    {"key": "calendar_start", "value": "20260101"},
    {"key": "calendar_end", "value": "20261231"},
]


# ── Fixtures ─────────────────────────────────────────────────


def _create_test_engine():
    """Create an engine pointing to the shared temp-file DB."""
    eng = create_engine(
        f"sqlite:///{_test_db_path}",
        connect_args={"check_same_thread": False},
        echo=False,
    )

    @event.listens_for(eng, "connect")
    def _set_pragma(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return eng


# One-time DB setup at module import
_engine = _create_test_engine()
Base.metadata.create_all(bind=_engine)

_SeedSession = sessionmaker(bind=_engine)
with _SeedSession() as _s:
    _s.execute(insert(AgencyRow), SAMPLE_AGENCIES)
    _s.execute(insert(StopRow), SAMPLE_STOPS)
    _s.execute(insert(RouteRow), SAMPLE_ROUTES)
    _s.execute(insert(CalendarRow), SAMPLE_CALENDAR)
    _s.execute(insert(CalendarDateRow), SAMPLE_CALENDAR_DATES)
    _s.execute(insert(TripRow), SAMPLE_TRIPS)
    _s.execute(insert(StopTimeRow), SAMPLE_STOP_TIMES)
    _s.execute(insert(DatasetMeta), SAMPLE_META)
    _s.commit()


@pytest.fixture
def db_session() -> Session:
    """Per-test DB session."""
    SessionLocal = sessionmaker(bind=_engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def client():
    """
    FastAPI TestClient wired to the test database.

    Overrides the get_db dependency so all endpoints use our seeded
    temp-file DB, and disables Redis.
    """
    from app.main import app
    from app.database import get_db
    from app.dependencies import get_redis

    SessionLocal = sessionmaker(bind=_engine)

    def _override_get_db():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    def _override_get_redis():
        return None

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_redis] = _override_get_redis

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


def pytest_sessionfinish(session, exitstatus):
    """Clean up temp DB file after all tests."""
    _engine.dispose()
    try:
        os.unlink(_test_db_path)
    except OSError:
        pass
