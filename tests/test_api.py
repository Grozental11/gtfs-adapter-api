"""
Integration tests for the API endpoints.

Uses FastAPI's TestClient to test the full request/response cycle
(router → service → repository → DB).
"""

from __future__ import annotations

import pytest


# ═══════════════════════════════════════════════════════════════
#  Health & Info
# ═══════════════════════════════════════════════════════════════


class TestHealthEndpoints:

    def test_health_check(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert data["data_loaded"] is True
        assert "timestamp" in data

    def test_dataset_info(self, client):
        resp = client.get("/api/v1/info")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_stops"] == 5
        assert data["total_routes"] == 3
        assert data["total_trips"] == 5
        assert data["total_stop_times"] == 13
        assert len(data["agencies"]) == 2
        assert data["calendar_start"] == "20260101"
        assert data["calendar_end"] == "20261231"


# ═══════════════════════════════════════════════════════════════
#  Stops API
# ═══════════════════════════════════════════════════════════════


class TestStopsAPI:

    def test_list_stops_no_filter(self, client):
        resp = client.get("/api/v1/stops")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 5

    def test_list_stops_with_query(self, client):
        resp = client.get("/api/v1/stops", params={"q": "דיזנגוף"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        assert any("דיזנגוף" in s["stop_name"] for s in data)

    def test_list_stops_with_code_query(self, client):
        resp = client.get("/api/v1/stops", params={"q": "21001"})
        assert resp.status_code == 200
        data = resp.json()
        assert any(s["stop_id"] == 1001 for s in data)

    def test_list_stops_pagination(self, client):
        resp1 = client.get("/api/v1/stops", params={"limit": 2, "offset": 0})
        resp2 = client.get("/api/v1/stops", params={"limit": 2, "offset": 2})
        assert resp1.status_code == 200
        assert resp2.status_code == 200
        ids1 = {s["stop_id"] for s in resp1.json()}
        ids2 = {s["stop_id"] for s in resp2.json()}
        assert ids1.isdisjoint(ids2)

    def test_list_stops_with_geo_filter(self, client):
        """Geo filter near Tel Aviv should exclude Jerusalem."""
        resp = client.get("/api/v1/stops", params={
            "lat": 32.07, "lon": 34.77, "radius_km": 2.0,
        })
        assert resp.status_code == 200
        data = resp.json()
        ids = {s["stop_id"] for s in data}
        assert 1001 in ids
        assert 2001 not in ids

    def test_nearby_stops(self, client):
        resp = client.get("/api/v1/stops/nearby", params={
            "lat": 32.0636, "lon": 34.7708, "radius_km": 2.0,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        # Should have distance_km field
        assert "distance_km" in data[0]
        # Closest stop should be Rothschild
        assert data[0]["stop_id"] == 1001
        assert data[0]["distance_km"] < 0.01

    def test_nearby_stops_sorted(self, client):
        resp = client.get("/api/v1/stops/nearby", params={
            "lat": 32.07, "lon": 34.77, "radius_km": 3.0,
        })
        data = resp.json()
        distances = [s["distance_km"] for s in data]
        assert distances == sorted(distances)

    def test_nearby_stops_missing_params(self, client):
        """lat and lon are required."""
        resp = client.get("/api/v1/stops/nearby")
        assert resp.status_code == 422  # Validation error

    def test_get_stop_by_id(self, client):
        resp = client.get("/api/v1/stops/1001")
        assert resp.status_code == 200
        data = resp.json()
        assert data["stop_id"] == 1001
        assert data["stop_name"] == "רוטשילד/הרצל"
        assert data["stop_lat"] == pytest.approx(32.0636)

    def test_get_stop_not_found(self, client):
        resp = client.get("/api/v1/stops/9999")
        assert resp.status_code == 404

    def test_routes_at_stop(self, client):
        resp = client.get("/api/v1/stops/1001/routes")
        assert resp.status_code == 200
        data = resp.json()
        short_names = {r["route_short_name"] for r in data}
        assert "5" in short_names
        assert "480" in short_names

    def test_arrivals_at_stop(self, client):
        resp = client.get("/api/v1/stops/1001/arrivals", params={
            "date": "2026-04-01",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 4

    def test_arrivals_at_stop_with_time_window(self, client):
        resp = client.get("/api/v1/stops/1001/arrivals", params={
            "date": "2026-04-01",
            "start_time": "06:00:00",
            "end_time": "08:00:00",
        })
        assert resp.status_code == 200
        data = resp.json()
        # 06:30 and 07:00 only
        assert len(data) == 2


# ═══════════════════════════════════════════════════════════════
#  Routes API
# ═══════════════════════════════════════════════════════════════


class TestRoutesAPI:

    def test_list_routes_no_filter(self, client):
        resp = client.get("/api/v1/routes")
        assert resp.status_code == 200
        assert len(resp.json()) == 3

    def test_list_routes_search(self, client):
        resp = client.get("/api/v1/routes", params={"q": "480"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["route_short_name"] == "480"

    def test_list_routes_by_agency(self, client):
        resp = client.get("/api/v1/routes", params={"agency_id": "5"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        assert all(r["agency_id"] == "5" for r in data)

    def test_list_routes_by_type(self, client):
        resp = client.get("/api/v1/routes", params={"route_type": 3})
        assert resp.status_code == 200
        assert len(resp.json()) == 3

    def test_get_route_by_id(self, client):
        resp = client.get("/api/v1/routes/200")
        assert resp.status_code == 200
        data = resp.json()
        assert data["route_short_name"] == "480"
        assert data["agency_id"] == "3"

    def test_get_route_not_found(self, client):
        resp = client.get("/api/v1/routes/9999")
        assert resp.status_code == 404

    def test_route_stops(self, client):
        resp = client.get("/api/v1/routes/100/stops")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 3
        # Ordered by stop_sequence
        assert data[0]["stop_sequence"] == 1
        assert data[1]["stop_sequence"] == 2
        assert data[2]["stop_sequence"] == 3
        assert data[0]["stop_name"] == "רוטשילד/הרצל"

    def test_route_stops_not_found(self, client):
        resp = client.get("/api/v1/routes/9999/stops")
        assert resp.status_code == 404

    def test_route_schedule_weekday(self, client):
        resp = client.get("/api/v1/routes/100/schedule", params={
            "date": "2026-04-01",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["route"]["route_short_name"] == "5"
        assert data["date"] == "20260401"
        assert len(data["trips"]) == 2

    def test_route_schedule_friday(self, client):
        resp = client.get("/api/v1/routes/200/schedule", params={
            "date": "2026-04-03",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["trips"]) == 1

    def test_route_schedule_not_found(self, client):
        resp = client.get("/api/v1/routes/9999/schedule", params={
            "date": "2026-04-01",
        })
        assert resp.status_code == 404

    def test_route_schedule_cancelled_day(self, client):
        resp = client.get("/api/v1/routes/100/schedule", params={
            "date": "2026-04-08",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["trips"]) == 0


# ═══════════════════════════════════════════════════════════════
#  Schedules API
# ═══════════════════════════════════════════════════════════════


class TestSchedulesAPI:

    def test_trip_stop_times(self, client):
        resp = client.get("/api/v1/schedules/trip/trip_5_morning")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 3
        assert data[0]["stop_sequence"] == 1
        assert data[0]["arrival_time"] == "07:00:00"

    def test_trip_stop_times_not_found(self, client):
        resp = client.get("/api/v1/schedules/trip/fake_trip")
        assert resp.status_code == 404

    def test_batch_arrivals(self, client):
        resp = client.get("/api/v1/schedules/arrivals", params={
            "stop_ids": "1001,1003",
            "date": "2026-04-01",
        })
        assert resp.status_code == 200
        data = resp.json()
        # Both stops should have arrivals
        assert len(data) >= 2
        # Should be sorted by arrival_time across both stops
        times = [a["arrival_time"] for a in data]
        assert times == sorted(times)

    def test_batch_arrivals_with_time_window(self, client):
        resp = client.get("/api/v1/schedules/arrivals", params={
            "stop_ids": "1001",
            "date": "2026-04-01",
            "start_time": "07:00:00",
            "end_time": "08:00:00",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert all(a["arrival_time"] >= "07:00:00" for a in data)
        assert all(a["arrival_time"] <= "08:00:00" for a in data)

    def test_batch_arrivals_invalid_ids(self, client):
        resp = client.get("/api/v1/schedules/arrivals", params={
            "stop_ids": "abc,def",
        })
        assert resp.status_code == 400

    def test_batch_arrivals_missing_param(self, client):
        resp = client.get("/api/v1/schedules/arrivals")
        assert resp.status_code == 422
