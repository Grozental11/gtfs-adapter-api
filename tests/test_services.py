"""
Unit tests for the service layer.

Tests service logic including ORM-to-Pydantic mapping
and caching behavior (without Redis).
"""

from __future__ import annotations

import pytest

from app.services.stop_service import StopService
from app.services.route_service import RouteService
from app.services.schedule_service import ScheduleService
from app.models.domain import Stop, StopWithDistance, Route, StopArrival, StopTime


# ═══════════════════════════════════════════════════════════════
#  StopService
# ═══════════════════════════════════════════════════════════════


class TestStopService:

    def test_get_stop_returns_pydantic_model(self, db_session):
        svc = StopService(db_session)
        stop = svc.get_stop(1001)
        assert isinstance(stop, Stop)
        assert stop.stop_id == 1001
        assert stop.stop_name == "רוטשילד/הרצל"
        assert stop.stop_lat == pytest.approx(32.0636)

    def test_get_stop_not_found(self, db_session):
        svc = StopService(db_session)
        assert svc.get_stop(9999) is None

    def test_get_stop_by_code(self, db_session):
        svc = StopService(db_session)
        stop = svc.get_stop_by_code("21003")
        assert stop is not None
        assert stop.stop_id == 1003

    def test_get_stop_by_code_not_found(self, db_session):
        svc = StopService(db_session)
        assert svc.get_stop_by_code("XXXXX") is None

    def test_search_stops_by_name(self, db_session):
        svc = StopService(db_session)
        results = svc.search_stops(query="כותל")
        assert len(results) == 1
        assert results[0].stop_id == 2002

    def test_search_stops_pagination(self, db_session):
        svc = StopService(db_session)
        page1 = svc.search_stops(limit=2, offset=0)
        page2 = svc.search_stops(limit=2, offset=2)
        assert len(page1) == 2
        assert len(page2) == 2
        ids1 = {s.stop_id for s in page1}
        ids2 = {s.stop_id for s in page2}
        assert ids1.isdisjoint(ids2)

    def test_get_stops_nearby_returns_distance(self, db_session):
        svc = StopService(db_session)
        results = svc.get_stops_nearby(32.0636, 34.7708, radius_km=2.0)
        assert len(results) >= 1
        assert all(isinstance(s, StopWithDistance) for s in results)
        assert results[0].distance_km < 0.01  # Rothschild is at the query point

    def test_get_stops_nearby_sorted_by_distance(self, db_session):
        svc = StopService(db_session)
        results = svc.get_stops_nearby(32.0700, 34.7720, radius_km=3.0)
        distances = [s.distance_km for s in results]
        assert distances == sorted(distances)

    def test_get_stops_nearby_excludes_far(self, db_session):
        svc = StopService(db_session)
        results = svc.get_stops_nearby(32.0636, 34.7708, radius_km=0.5)
        ids = {s.stop_id for s in results}
        assert 2001 not in ids  # Jerusalem

    def test_count(self, db_session):
        svc = StopService(db_session)
        assert svc.count() == 5

    def test_works_without_redis(self, db_session):
        """Service should work fine when redis_client is None."""
        svc = StopService(db_session, redis_client=None)
        stop = svc.get_stop(1001)
        assert stop is not None


# ═══════════════════════════════════════════════════════════════
#  RouteService
# ═══════════════════════════════════════════════════════════════


class TestRouteService:

    def test_get_route_returns_pydantic_model(self, db_session):
        svc = RouteService(db_session)
        route = svc.get_route(100)
        assert isinstance(route, Route)
        assert route.route_short_name == "5"
        assert route.agency_id == "5"

    def test_get_route_not_found(self, db_session):
        svc = RouteService(db_session)
        assert svc.get_route(9999) is None

    def test_search_routes_by_line_number(self, db_session):
        svc = RouteService(db_session)
        results = svc.search_routes(query="480")
        assert len(results) == 1
        assert results[0].route_id == 200

    def test_search_routes_by_agency(self, db_session):
        svc = RouteService(db_session)
        results = svc.search_routes(agency_id="3")
        assert len(results) == 1  # Only Egged's 480

    def test_get_routes_for_stop(self, db_session):
        svc = RouteService(db_session)
        routes = svc.get_routes_for_stop(1001)
        short_names = {r.route_short_name for r in routes}
        assert "5" in short_names
        assert "480" in short_names
        assert "25" in short_names

    def test_get_routes_for_stop_jerusalem(self, db_session):
        svc = RouteService(db_session)
        routes = svc.get_routes_for_stop(2001)
        assert len(routes) == 1
        assert routes[0].route_short_name == "480"

    def test_get_route_stops(self, db_session):
        svc = RouteService(db_session)
        stops = svc.get_route_stops(100)
        assert len(stops) == 3
        assert stops[0]["stop_sequence"] == 1
        assert stops[2]["stop_sequence"] == 3

    def test_get_route_stops_empty(self, db_session):
        svc = RouteService(db_session)
        stops = svc.get_route_stops(9999)
        assert stops == []

    def test_count(self, db_session):
        svc = RouteService(db_session)
        assert svc.count() == 3


# ═══════════════════════════════════════════════════════════════
#  ScheduleService
# ═══════════════════════════════════════════════════════════════


class TestScheduleService:

    def test_get_trip_stop_times(self, db_session):
        svc = ScheduleService(db_session)
        times = svc.get_trip_stop_times("trip_5_morning")
        assert len(times) == 3
        assert all(isinstance(t, StopTime) for t in times)
        assert times[0].stop_sequence == 1
        assert times[0].arrival_time == "07:00:00"

    def test_get_trip_stop_times_not_found(self, db_session):
        svc = ScheduleService(db_session)
        times = svc.get_trip_stop_times("fake_trip")
        assert times == []

    def test_get_schedule_for_route_weekday(self, db_session):
        """Route 5 on a weekday should return 2 trips sorted by departure."""
        svc = ScheduleService(db_session)
        result = svc.get_schedule_for_route(100, date_str="2026-04-01")
        assert "route" in result
        assert result["route"]["route_short_name"] == "5"
        assert len(result["trips"]) == 2
        # First trip should be the morning one
        first_dep = result["trips"][0]["stop_times"][0]["departure_time"]
        second_dep = result["trips"][1]["stop_times"][0]["departure_time"]
        assert first_dep < second_dep

    def test_get_schedule_for_route_friday(self, db_session):
        """Route 480 on Friday should only have the Friday trip."""
        svc = ScheduleService(db_session)
        result = svc.get_schedule_for_route(200, date_str="2026-04-03")
        assert len(result["trips"]) == 1
        assert result["trips"][0]["trip"]["trip_id"] == "trip_480_friday"

    def test_get_schedule_for_route_not_found(self, db_session):
        svc = ScheduleService(db_session)
        result = svc.get_schedule_for_route(9999, date_str="2026-04-01")
        assert "error" in result

    def test_get_schedule_for_route_on_cancelled_day(self, db_session):
        """Holiday cancellation — no trips."""
        svc = ScheduleService(db_session)
        result = svc.get_schedule_for_route(100, date_str="2026-04-08")
        assert len(result["trips"]) == 0

    def test_get_arrivals_at_stop(self, db_session):
        svc = ScheduleService(db_session)
        arrivals = svc.get_arrivals_at_stop(1001, date_str="2026-04-01")
        assert len(arrivals) == 4
        assert all(isinstance(a, StopArrival) for a in arrivals)

    def test_get_arrivals_at_stop_time_window(self, db_session):
        svc = ScheduleService(db_session)
        arrivals = svc.get_arrivals_at_stop(
            1001, date_str="2026-04-01",
            start_time="07:00:00", end_time="09:00:00",
        )
        assert len(arrivals) == 2  # 07:00 and 08:15
        assert all(a.arrival_time >= "07:00:00" for a in arrivals)
        assert all(a.arrival_time <= "09:00:00" for a in arrivals)

    def test_get_arrivals_at_stop_includes_route_info(self, db_session):
        svc = ScheduleService(db_session)
        arrivals = svc.get_arrivals_at_stop(1001, date_str="2026-04-01")
        for a in arrivals:
            assert a.route_short_name in ("5", "480", "25")
            assert a.trip_headsign != ""

    def test_parse_date_yyyymmdd(self, db_session):
        date_str, weekday = ScheduleService._parse_date("20260401")
        assert date_str == "20260401"

    def test_parse_date_iso(self, db_session):
        date_str, weekday = ScheduleService._parse_date("2026-04-01")
        assert date_str == "20260401"

    def test_parse_date_none_uses_today(self, db_session):
        date_str, weekday = ScheduleService._parse_date(None)
        assert len(date_str) == 8  # YYYYMMDD format
