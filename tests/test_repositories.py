"""
Unit tests for the repository layer.

Tests run against an in-memory SQLite DB seeded with sample GTFS data.
"""

from __future__ import annotations

import pytest

from app.repositories.stop_repository import StopRepository
from app.repositories.route_repository import RouteRepository
from app.repositories.trip_repository import TripRepository


# ═══════════════════════════════════════════════════════════════
#  StopRepository
# ═══════════════════════════════════════════════════════════════


class TestStopRepository:

    def test_get_by_id_found(self, db_session):
        repo = StopRepository(db_session)
        stop = repo.get_by_id(1001)
        assert stop is not None
        assert stop.stop_name == "רוטשילד/הרצל"
        assert stop.stop_lat == pytest.approx(32.0636)

    def test_get_by_id_not_found(self, db_session):
        repo = StopRepository(db_session)
        assert repo.get_by_id(9999) is None

    def test_find_by_code(self, db_session):
        repo = StopRepository(db_session)
        stop = repo.find_by_code("21002")
        assert stop is not None
        assert stop.stop_id == 1002
        assert "דיזנגוף" in stop.stop_name

    def test_find_by_code_not_found(self, db_session):
        repo = StopRepository(db_session)
        assert repo.find_by_code("XXXXX") is None

    def test_find_by_name_hebrew(self, db_session):
        repo = StopRepository(db_session)
        results = repo.find_by_name("דיזנגוף")
        assert len(results) >= 1
        assert any("דיזנגוף" in s.stop_name for s in results)

    def test_find_by_name_partial_match(self, db_session):
        repo = StopRepository(db_session)
        results = repo.find_by_name("רוטשילד")
        assert len(results) == 1
        assert results[0].stop_id == 1001

    def test_find_by_name_no_match(self, db_session):
        repo = StopRepository(db_session)
        results = repo.find_by_name("nonexistent_stop_xyz")
        assert results == []

    def test_find_by_location_within_radius(self, db_session):
        """Stops near Tel Aviv center should be returned."""
        repo = StopRepository(db_session)
        # Query near Rothschild blvd
        results = repo.find_by_location(32.0636, 34.7708, radius_km=2.0)
        assert len(results) >= 2
        # Closest should be Rothschild itself (distance ≈ 0)
        closest_stop, closest_dist = results[0]
        assert closest_stop.stop_id == 1001
        assert closest_dist < 0.01

    def test_find_by_location_sorted_by_distance(self, db_session):
        repo = StopRepository(db_session)
        results = repo.find_by_location(32.0700, 34.7720, radius_km=3.0)
        distances = [d for _, d in results]
        assert distances == sorted(distances)

    def test_find_by_location_excludes_far_stops(self, db_session):
        """Jerusalem stops should NOT appear when querying near Tel Aviv."""
        repo = StopRepository(db_session)
        results = repo.find_by_location(32.0636, 34.7708, radius_km=1.0)
        stop_ids = {s.stop_id for s, _ in results}
        assert 2001 not in stop_ids  # Jerusalem CBS
        assert 2002 not in stop_ids  # Western Wall

    def test_find_by_location_with_limit(self, db_session):
        repo = StopRepository(db_session)
        results = repo.find_by_location(32.0700, 34.7720, radius_km=5.0, limit=2)
        assert len(results) <= 2

    def test_get_all_with_pagination(self, db_session):
        repo = StopRepository(db_session)
        page1 = repo.get_all(limit=3, offset=0)
        page2 = repo.get_all(limit=3, offset=3)
        assert len(page1) == 3
        assert len(page2) == 2  # only 5 stops total
        # No overlap
        ids1 = {s.stop_id for s in page1}
        ids2 = {s.stop_id for s in page2}
        assert ids1.isdisjoint(ids2)

    def test_count(self, db_session):
        repo = StopRepository(db_session)
        assert repo.count() == 5

    def test_search_text_only(self, db_session):
        repo = StopRepository(db_session)
        results = repo.search(query="אלנבי")
        assert len(results) == 1
        assert results[0].stop_id == 1003

    def test_search_by_code(self, db_session):
        repo = StopRepository(db_session)
        results = repo.search(query="32001")
        assert any(s.stop_id == 2001 for s in results)

    def test_search_combined_text_and_geo(self, db_session):
        repo = StopRepository(db_session)
        # Search for stops with "ירושלים" near Jerusalem
        results = repo.search(
            query="ירושלים",
            lat=31.78, lon=35.20, radius_km=5.0,
        )
        assert len(results) >= 1
        assert all("ירושלים" in s.stop_desc or "ירושלים" in s.stop_name for s in results)


# ═══════════════════════════════════════════════════════════════
#  RouteRepository
# ═══════════════════════════════════════════════════════════════


class TestRouteRepository:

    def test_get_by_id(self, db_session):
        repo = RouteRepository(db_session)
        route = repo.get_by_id(100)
        assert route is not None
        assert route.route_short_name == "5"
        assert route.agency_id == "5"

    def test_get_by_id_not_found(self, db_session):
        repo = RouteRepository(db_session)
        assert repo.get_by_id(9999) is None

    def test_find_by_short_name(self, db_session):
        repo = RouteRepository(db_session)
        results = repo.find_by_short_name("480")
        assert len(results) == 1
        assert results[0].route_id == 200

    def test_find_by_short_name_partial(self, db_session):
        repo = RouteRepository(db_session)
        # "5" matches "5" and "25"
        results = repo.find_by_short_name("5")
        assert len(results) >= 2

    def test_find_by_agency(self, db_session):
        repo = RouteRepository(db_session)
        dan_routes = repo.find_by_agency("5")  # Dan
        assert len(dan_routes) == 2  # route 5 and route 25
        assert all(r.agency_id == "5" for r in dan_routes)

    def test_find_by_agency_egged(self, db_session):
        repo = RouteRepository(db_session)
        egged_routes = repo.find_by_agency("3")
        assert len(egged_routes) == 1
        assert egged_routes[0].route_short_name == "480"

    def test_find_by_stop(self, db_session):
        """Stop 1001 (Rothschild) is served by routes 5, 480, and 25."""
        repo = RouteRepository(db_session)
        routes = repo.find_by_stop(1001)
        route_ids = {r.route_id for r in routes}
        assert 100 in route_ids   # route 5
        assert 200 in route_ids   # route 480
        assert 300 in route_ids   # route 25

    def test_find_by_stop_jerusalem(self, db_session):
        """Stop 2001 (Jerusalem CBS) is only served by route 480."""
        repo = RouteRepository(db_session)
        routes = repo.find_by_stop(2001)
        assert len(routes) == 1
        assert routes[0].route_id == 200

    def test_search_by_long_name(self, db_session):
        repo = RouteRepository(db_session)
        results = repo.search(query="ירושלים")
        assert any(r.route_id == 200 for r in results)

    def test_search_by_route_type(self, db_session):
        repo = RouteRepository(db_session)
        bus_routes = repo.search(route_type=3)
        assert len(bus_routes) == 3  # all are buses

    def test_search_combined_filters(self, db_session):
        repo = RouteRepository(db_session)
        results = repo.search(query="5", agency_id="5")
        # Should match Dan's routes with "5" in name (route 5 and route 25)
        assert len(results) == 2

    def test_get_route_stops_ordered(self, db_session):
        """Route 5 stops should come back in sequence order."""
        repo = RouteRepository(db_session)
        stops = repo.get_route_stops(100)
        assert len(stops) == 3
        assert stops[0]["stop_id"] == 1001  # seq 1
        assert stops[1]["stop_id"] == 1003  # seq 2
        assert stops[2]["stop_id"] == 1002  # seq 3

    def test_get_route_stops_nonexistent(self, db_session):
        repo = RouteRepository(db_session)
        stops = repo.get_route_stops(9999)
        assert stops == []

    def test_count(self, db_session):
        repo = RouteRepository(db_session)
        assert repo.count() == 3


# ═══════════════════════════════════════════════════════════════
#  TripRepository
# ═══════════════════════════════════════════════════════════════


class TestTripRepository:

    def test_get_by_id(self, db_session):
        repo = TripRepository(db_session)
        trip = repo.get_by_id("trip_5_morning")
        assert trip is not None
        assert trip.route_id == 100
        assert trip.trip_headsign == "דיזנגוף"

    # ── Calendar logic ───────────────────────────────────────

    def test_active_service_ids_on_weekday(self, db_session):
        """
        Wednesday 2026-04-01 (weekday_index=2 for Wed).
        Should include weekday_svc (active Sun-Thu).
        """
        repo = TripRepository(db_session)
        ids = repo._active_service_ids("20260401", 2)  # Wednesday
        assert "weekday_svc" in ids
        assert "friday_svc" not in ids
        assert "shabbat_svc" not in ids

    def test_active_service_ids_on_friday(self, db_session):
        """Friday — should include friday_svc but not weekday_svc."""
        repo = TripRepository(db_session)
        ids = repo._active_service_ids("20260403", 4)  # Friday
        assert "friday_svc" in ids
        assert "weekday_svc" not in ids

    def test_active_service_ids_holiday_removal(self, db_session):
        """
        2026-04-08 (Wednesday, weekday_index=2) has a calendar_dates
        removal for weekday_svc. Should be empty for weekday.
        """
        repo = TripRepository(db_session)
        ids = repo._active_service_ids("20260408", 2)
        assert "weekday_svc" not in ids

    def test_active_service_ids_holiday_addition(self, db_session):
        """
        2026-04-11 (Saturday) has a special addition for holiday_special.
        """
        repo = TripRepository(db_session)
        ids = repo._active_service_ids("20260411", 5)  # Saturday
        assert "holiday_special" in ids
        assert "shabbat_svc" in ids  # regular Saturday service still active

    def test_active_service_ids_outside_date_range(self, db_session):
        """Date outside calendar range should return nothing (for regular)."""
        repo = TripRepository(db_session)
        ids = repo._active_service_ids("20270601", 0)  # Far future Monday
        assert "weekday_svc" not in ids

    # ── Trip queries ─────────────────────────────────────────

    def test_find_by_route_and_date_weekday(self, db_session):
        """Route 5 (id=100) on a weekday should have 2 trips."""
        repo = TripRepository(db_session)
        trips = repo.find_by_route_and_date(100, "20260401", 2)  # Wednesday
        assert len(trips) == 2
        trip_ids = {t.trip_id for t in trips}
        assert "trip_5_morning" in trip_ids
        assert "trip_5_noon" in trip_ids

    def test_find_by_route_and_date_friday(self, db_session):
        """Route 480 (id=200) on Friday should have only the Friday trip."""
        repo = TripRepository(db_session)
        trips = repo.find_by_route_and_date(200, "20260403", 4)
        assert len(trips) == 1
        assert trips[0].trip_id == "trip_480_friday"

    def test_find_by_route_and_date_on_cancelled_day(self, db_session):
        """No weekday trips on the holiday cancellation date."""
        repo = TripRepository(db_session)
        trips = repo.find_by_route_and_date(100, "20260408", 2)
        assert len(trips) == 0

    # ── Stop times ───────────────────────────────────────────

    def test_get_stop_times_ordered(self, db_session):
        repo = TripRepository(db_session)
        times = repo.get_stop_times("trip_5_morning")
        assert len(times) == 3
        # Verify order
        assert times[0].stop_sequence == 1
        assert times[1].stop_sequence == 2
        assert times[2].stop_sequence == 3
        assert times[0].arrival_time == "07:00:00"

    def test_get_stop_times_empty(self, db_session):
        repo = TripRepository(db_session)
        times = repo.get_stop_times("nonexistent_trip")
        assert times == []

    # ── Arrivals at stop ─────────────────────────────────────

    def test_find_arrivals_at_stop(self, db_session):
        """
        Stop 1001 on a weekday is served by trips:
        - trip_480_morning (06:30)
        - trip_5_morning (07:00)
        - trip_25_morning (08:15)
        - trip_5_noon (12:00)
        """
        repo = TripRepository(db_session)
        arrivals = repo.find_arrivals_at_stop(1001, "20260401", 2)
        assert len(arrivals) == 4
        # Should be sorted by arrival_time
        times = [a["arrival_time"] for a in arrivals]
        assert times == sorted(times)

    def test_find_arrivals_at_stop_time_window(self, db_session):
        """Filter arrivals to morning window only."""
        repo = TripRepository(db_session)
        arrivals = repo.find_arrivals_at_stop(
            1001, "20260401", 2,
            start_time="06:00:00", end_time="09:00:00"
        )
        # Should include 06:30, 07:00, 08:15 but NOT 12:00
        assert len(arrivals) == 3
        assert all(a["arrival_time"] <= "09:00:00" for a in arrivals)

    def test_find_arrivals_at_stop_on_cancelled_day(self, db_session):
        """No arrivals when calendar exception removes service."""
        repo = TripRepository(db_session)
        arrivals = repo.find_arrivals_at_stop(1001, "20260408", 2)
        assert len(arrivals) == 0

    def test_find_arrivals_at_stop_includes_route_info(self, db_session):
        repo = TripRepository(db_session)
        arrivals = repo.find_arrivals_at_stop(1001, "20260401", 2)
        first = arrivals[0]
        assert "route_id" in first
        assert "route_short_name" in first
        assert "trip_headsign" in first
        assert first["route_short_name"] in ("5", "480", "25")
