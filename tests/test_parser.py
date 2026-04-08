"""
Unit tests for the GTFS parser.

Tests CSV parsing with sample data files.
"""

from __future__ import annotations

import os
import pytest
from pathlib import Path

from app.loader.parser import GTFSParser


@pytest.fixture
def sample_data_dir(tmp_path):
    """Create a temp directory with sample GTFS CSV files."""
    # agency.txt
    (tmp_path / "agency.txt").write_text(
        "agency_id,agency_name,agency_url,agency_timezone,agency_lang\n"
        '3,אגד,https://www.egged.co.il,Asia/Jerusalem,he\n'
        '5,דן,https://www.dan.co.il,Asia/Jerusalem,he\n',
        encoding="utf-8",
    )

    # stops.txt
    (tmp_path / "stops.txt").write_text(
        "stop_id,stop_code,stop_name,stop_desc,stop_lat,stop_lon,location_type,parent_station,zone_id\n"
        "1001,21001,רוטשילד/הרצל,תל אביב,32.0636,34.7708,0,,1\n"
        "1002,21002,דיזנגוף,תל אביב,32.0780,34.7740,0,,1\n",
        encoding="utf-8",
    )

    # routes.txt
    (tmp_path / "routes.txt").write_text(
        "route_id,agency_id,route_short_name,route_long_name,route_desc,route_type,route_color,route_text_color\n"
        "100,5,5,רוטשילד - דיזנגוף,קו 5,3,FF0000,FFFFFF\n",
        encoding="utf-8",
    )

    # calendar.txt
    (tmp_path / "calendar.txt").write_text(
        "service_id,sunday,monday,tuesday,wednesday,thursday,friday,saturday,start_date,end_date\n"
        "weekday,1,1,1,1,1,0,0,20260101,20261231\n",
        encoding="utf-8",
    )

    return tmp_path


class TestGTFSParser:

    def test_parse_agencies(self, sample_data_dir):
        parser = GTFSParser(sample_data_dir, batch_size=100)
        batches = list(parser.parse_agencies())
        assert len(batches) == 1
        rows = batches[0]
        assert len(rows) == 2
        assert rows[0]["agency_id"] == "3"
        assert rows[0]["agency_name"] == "אגד"

    def test_parse_stops(self, sample_data_dir):
        parser = GTFSParser(sample_data_dir, batch_size=100)
        batches = list(parser.parse_stops())
        assert len(batches) == 1
        rows = batches[0]
        assert len(rows) == 2
        assert rows[0]["stop_id"] == "1001"
        assert rows[0]["stop_name"] == "רוטשילד/הרצל"
        assert rows[0]["stop_lat"] == "32.0636"

    def test_parse_routes(self, sample_data_dir):
        parser = GTFSParser(sample_data_dir, batch_size=100)
        batches = list(parser.parse_routes())
        rows = batches[0]
        assert len(rows) == 1
        assert rows[0]["route_short_name"] == "5"

    def test_parse_calendar(self, sample_data_dir):
        parser = GTFSParser(sample_data_dir, batch_size=100)
        batches = list(parser.parse_calendar())
        rows = batches[0]
        assert len(rows) == 1
        assert rows[0]["service_id"] == "weekday"
        assert rows[0]["sunday"] == "1"
        assert rows[0]["friday"] == "0"

    def test_batch_splitting(self, sample_data_dir):
        """With batch_size=1, each row should be a separate batch."""
        parser = GTFSParser(sample_data_dir, batch_size=1)
        batches = list(parser.parse_stops())
        assert len(batches) == 2
        assert len(batches[0]) == 1
        assert len(batches[1]) == 1

    def test_missing_file_yields_nothing(self, sample_data_dir):
        parser = GTFSParser(sample_data_dir, batch_size=100)
        batches = list(parser.parse_stop_times())  # stop_times.txt doesn't exist
        assert batches == []

    def test_missing_columns_filled_with_empty(self, sample_data_dir):
        """If a column is missing from the CSV, it should default to ''."""
        # Create a stops.txt with fewer columns
        (sample_data_dir / "stops.txt").write_text(
            "stop_id,stop_name,stop_lat,stop_lon\n"
            "9999,TestStop,32.0,34.7\n",
            encoding="utf-8",
        )
        parser = GTFSParser(sample_data_dir, batch_size=100)
        batches = list(parser.parse_stops())
        row = batches[0][0]
        assert row["stop_id"] == "9999"
        assert row["stop_code"] == ""  # missing column → empty
        assert row["zone_id"] == ""

    def test_utf8_bom_handling(self, sample_data_dir):
        """Parser should handle UTF-8 BOM (common in Windows-generated CSVs)."""
        bom = "\ufeff"
        (sample_data_dir / "agency.txt").write_text(
            bom + "agency_id,agency_name,agency_url,agency_timezone,agency_lang\n"
            "99,TestAgency,http://test.com,Asia/Jerusalem,he\n",
            encoding="utf-8",
        )
        parser = GTFSParser(sample_data_dir, batch_size=100)
        batches = list(parser.parse_agencies())
        row = batches[0][0]
        assert row["agency_id"] == "99"  # BOM should not corrupt the first field


# ═══════════════════════════════════════════════════════════════
#  Haversine test
# ═══════════════════════════════════════════════════════════════


class TestHaversine:

    def test_haversine_same_point(self):
        from app.repositories.base import BaseRepository
        dist = BaseRepository.haversine_km(32.0, 34.0, 32.0, 34.0)
        assert dist == pytest.approx(0.0, abs=0.001)

    def test_haversine_known_distance(self):
        """Tel Aviv to Jerusalem ≈ 54 km."""
        from app.repositories.base import BaseRepository
        dist = BaseRepository.haversine_km(32.0853, 34.7818, 31.7683, 35.2137)
        assert 50 < dist < 60

    def test_haversine_symmetry(self):
        from app.repositories.base import BaseRepository
        d1 = BaseRepository.haversine_km(32.0, 34.0, 31.0, 35.0)
        d2 = BaseRepository.haversine_km(31.0, 35.0, 32.0, 34.0)
        assert d1 == pytest.approx(d2, rel=1e-6)
