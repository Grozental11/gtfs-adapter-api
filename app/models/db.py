"""
SQLAlchemy ORM table definitions for the GTFS data.

Indexed heavily on columns used in joins and lookups.
"""

from sqlalchemy import Column, Float, Index, Integer, String, SmallInteger
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""

    pass


class AgencyRow(Base):
    __tablename__ = "agency"

    agency_id = Column(String, primary_key=True)
    agency_name = Column(String, nullable=False, default="")
    agency_url = Column(String, default="")
    agency_timezone = Column(String, default="Asia/Jerusalem")
    agency_lang = Column(String, default="he")


class StopRow(Base):
    __tablename__ = "stops"

    stop_id = Column(Integer, primary_key=True)
    stop_code = Column(String, default="", index=True)
    stop_name = Column(String, default="")
    stop_desc = Column(String, default="")
    stop_lat = Column(Float, nullable=False)
    stop_lon = Column(Float, nullable=False)
    location_type = Column(SmallInteger, default=0)
    parent_station = Column(String, default="")
    zone_id = Column(String, default="")

    __table_args__ = (
        Index("ix_stops_location", "stop_lat", "stop_lon"),
        Index("ix_stops_name", "stop_name"),
    )


class RouteRow(Base):
    __tablename__ = "routes"

    route_id = Column(Integer, primary_key=True)
    agency_id = Column(String, default="", index=True)
    route_short_name = Column(String, default="")
    route_long_name = Column(String, default="")
    route_desc = Column(String, default="")
    route_type = Column(SmallInteger, default=3)
    route_color = Column(String, default="")
    route_text_color = Column(String, default="")

    __table_args__ = (
        Index("ix_routes_short_name", "route_short_name"),
    )


class TripRow(Base):
    __tablename__ = "trips"

    trip_id = Column(String, primary_key=True)
    route_id = Column(Integer, nullable=False, index=True)
    service_id = Column(String, nullable=False, index=True)
    trip_headsign = Column(String, default="")
    direction_id = Column(SmallInteger, default=0)
    shape_id = Column(String, default="")

    __table_args__ = (
        Index("ix_trips_route_service", "route_id", "service_id"),
    )


class StopTimeRow(Base):
    __tablename__ = "stop_times"

    # Composite PK: trip_id + stop_sequence
    trip_id = Column(String, primary_key=True)
    stop_sequence = Column(Integer, primary_key=True)
    arrival_time = Column(String, default="")
    departure_time = Column(String, default="")
    stop_id = Column(Integer, nullable=False, index=True)
    pickup_type = Column(SmallInteger, default=0)
    drop_off_type = Column(SmallInteger, default=0)

    __table_args__ = (
        Index("ix_stop_times_stop", "stop_id"),
        Index("ix_stop_times_trip", "trip_id"),
    )


class CalendarRow(Base):
    __tablename__ = "calendar"

    service_id = Column(String, primary_key=True)
    sunday = Column(SmallInteger, default=0)
    monday = Column(SmallInteger, default=0)
    tuesday = Column(SmallInteger, default=0)
    wednesday = Column(SmallInteger, default=0)
    thursday = Column(SmallInteger, default=0)
    friday = Column(SmallInteger, default=0)
    saturday = Column(SmallInteger, default=0)
    start_date = Column(String, nullable=False)
    end_date = Column(String, nullable=False)


class CalendarDateRow(Base):
    __tablename__ = "calendar_dates"

    # Composite PK
    service_id = Column(String, primary_key=True)
    date = Column(String, primary_key=True)
    exception_type = Column(SmallInteger, default=1)

    __table_args__ = (
        Index("ix_calendar_dates_date", "date"),
    )


class DatasetMeta(Base):
    """Tracks when the dataset was last refreshed."""

    __tablename__ = "dataset_meta"

    key = Column(String, primary_key=True)
    value = Column(String, default="")
