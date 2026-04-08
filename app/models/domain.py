"""
Pydantic domain models — the API's public contract.

These are the shapes returned by the REST endpoints.
They are decoupled from SQLAlchemy ORM models so the API surface
can evolve independently of the DB schema.
"""

from __future__ import annotations

from enum import IntEnum

from pydantic import BaseModel, ConfigDict, Field


# ── Enums ────────────────────────────────────────────────────


class LocationType(IntEnum):
    """GTFS location_type values."""

    STOP = 0
    STATION = 1
    ENTRANCE_EXIT = 2
    GENERIC_NODE = 3
    BOARDING_AREA = 4


class RouteType(IntEnum):
    """GTFS route_type values (only the common ones)."""

    TRAM = 0
    SUBWAY = 1
    RAIL = 2
    BUS = 3
    FERRY = 4
    CABLE_TRAM = 5
    AERIAL_LIFT = 6
    FUNICULAR = 7
    TROLLEYBUS = 11
    MONORAIL = 12


class ExceptionType(IntEnum):
    """calendar_dates.txt exception_type."""

    ADDED = 1
    REMOVED = 2


# ── Domain Models ────────────────────────────────────────────


class Agency(BaseModel):
    """A public-transport operator (e.g. Dan, Egged, Metropoline)."""

    agency_id: str
    agency_name: str
    agency_url: str = ""
    agency_timezone: str = "Asia/Jerusalem"
    agency_lang: str = "he"

    model_config = ConfigDict(from_attributes=True)


class Stop(BaseModel):
    """A bus/train stop or station."""

    stop_id: int
    stop_code: str = ""
    stop_name: str = ""
    stop_desc: str = ""
    stop_lat: float
    stop_lon: float
    location_type: int = LocationType.STOP
    parent_station: str = ""
    zone_id: str = ""

    model_config = ConfigDict(from_attributes=True)


class StopWithDistance(Stop):
    """A stop enriched with distance from a query point."""

    distance_km: float = Field(
        ..., description="Distance in kilometres from the query coordinates"
    )


class Route(BaseModel):
    """A transit route / line (e.g. line 5, line 480)."""

    route_id: int
    agency_id: str = ""
    route_short_name: str = ""
    route_long_name: str = ""
    route_desc: str = ""
    route_type: int = RouteType.BUS
    route_color: str = ""
    route_text_color: str = ""

    model_config = ConfigDict(from_attributes=True)


class Trip(BaseModel):
    """A single journey made by a vehicle on a specific route."""

    trip_id: str
    route_id: int
    service_id: str
    trip_headsign: str = ""
    direction_id: int = 0
    shape_id: str = ""

    model_config = ConfigDict(from_attributes=True)


class StopTime(BaseModel):
    """A scheduled arrival/departure at a stop within a trip."""

    trip_id: str
    arrival_time: str = ""  # HH:MM:SS — can exceed 24:00:00
    departure_time: str = ""
    stop_id: int
    stop_sequence: int
    pickup_type: int = 0
    drop_off_type: int = 0

    model_config = ConfigDict(from_attributes=True)


class Calendar(BaseModel):
    """Weekly service schedule."""

    service_id: str
    sunday: bool
    monday: bool
    tuesday: bool
    wednesday: bool
    thursday: bool
    friday: bool
    saturday: bool
    start_date: str  # YYYYMMDD
    end_date: str

    model_config = ConfigDict(from_attributes=True)


class CalendarDate(BaseModel):
    """Exception to the weekly schedule (holiday additions/removals)."""

    service_id: str
    date: str  # YYYYMMDD
    exception_type: int = ExceptionType.ADDED

    model_config = ConfigDict(from_attributes=True)


# ── Composite / Response Models ──────────────────────────────


class StopArrival(BaseModel):
    """A single upcoming arrival at a stop — combines trip & stop_time data."""

    trip_id: str
    route_id: int
    route_short_name: str = ""
    route_long_name: str = ""
    trip_headsign: str = ""
    arrival_time: str = ""
    departure_time: str = ""
    stop_sequence: int = 0


class TripDetail(BaseModel):
    """A trip with its ordered stop times."""

    trip: Trip
    stop_times: list[StopTime] = []


class RouteSchedule(BaseModel):
    """Complete schedule for a route on a given date."""

    route: Route
    date: str
    trips: list[TripDetail] = []


class DatasetInfo(BaseModel):
    """Metadata about the loaded GTFS dataset."""

    last_updated: str = ""
    agencies: list[Agency] = []
    total_stops: int = 0
    total_routes: int = 0
    total_trips: int = 0
    total_stop_times: int = 0
    calendar_start: str = ""
    calendar_end: str = ""


class PaginatedResponse(BaseModel):
    """Wrapper for paginated list endpoints."""

    items: list = []
    total: int = 0
    limit: int = 50
    offset: int = 0
