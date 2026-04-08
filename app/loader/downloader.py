"""
GTFS ZIP downloader.

Downloads the Israel MOT GTFS data and extracts it to a local directory.
"""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class GTFSDownloader:
    """Downloads and extracts the GTFS data archive from the MOT server."""

    def __init__(self, settings=None) -> None:
        self._settings = settings or get_settings()
        self._url = self._settings.gtfs_url
        self._data_dir = Path(self._settings.gtfs_data_dir)

    def download_and_extract(self) -> Path:
        """
        Download the GTFS ZIP and extract its contents.

        Returns the path to the directory containing the extracted CSV files.
        """
        self._data_dir.mkdir(parents=True, exist_ok=True)

        logger.info("⬇️  Downloading GTFS data from %s", self._url)

        # Download to a temp file first
        with tempfile.NamedTemporaryFile(
            suffix=".zip", delete=False, dir=str(self._data_dir)
        ) as tmp:
            tmp_path = Path(tmp.name)

        try:
            with httpx.Client(timeout=300, follow_redirects=True) as client:
                with client.stream("GET", self._url) as response:
                    response.raise_for_status()
                    total = int(response.headers.get("content-length", 0))
                    downloaded = 0

                    with open(tmp_path, "wb") as f:
                        for chunk in response.iter_bytes(chunk_size=1024 * 256):
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total:
                                pct = (downloaded / total) * 100
                                if downloaded % (1024 * 1024 * 10) < 1024 * 256:
                                    logger.info(
                                        "   %.1f MB / %.1f MB (%.0f%%)",
                                        downloaded / 1e6,
                                        total / 1e6,
                                        pct,
                                    )

            logger.info(
                "✅ Download complete (%.1f MB)", tmp_path.stat().st_size / 1e6
            )

            # Extract
            extract_dir = self._data_dir / "extracted"
            if extract_dir.exists():
                shutil.rmtree(extract_dir)
            extract_dir.mkdir()

            logger.info("📦 Extracting to %s", extract_dir)
            with zipfile.ZipFile(tmp_path, "r") as zf:
                zf.extractall(extract_dir)

            logger.info("✅ Extraction complete")
            return extract_dir

        finally:
            # Clean up the ZIP file
            if tmp_path.exists():
                tmp_path.unlink()

    def get_extracted_dir(self) -> Path | None:
        """Return the extracted directory if it exists."""
        extract_dir = self._data_dir / "extracted"
        return extract_dir if extract_dir.exists() else None
