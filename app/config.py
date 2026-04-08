"""
Application configuration via environment variables.
Uses pydantic-settings for type-safe, validated configuration.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the GTFS Adapter API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Application ──────────────────────────────────────────
    app_host: str = "0.0.0.0"
    app_port: int = 8080
    app_log_level: str = "info"

    # ── Database ─────────────────────────────────────────────
    database_path: str = "/data/gtfs.db"

    # ── Redis ────────────────────────────────────────────────
    redis_url: str = "redis://redis:6379/0"
    cache_ttl_seconds: int = 3600

    # ── GTFS Data Source ─────────────────────────────────────
    gtfs_url: str = (
        "https://gtfs.mot.gov.il/gtfsfiles/israel-public-transportation.zip"
    )
    gtfs_data_dir: str = "/data/gtfs_raw"

    @property
    def database_url(self) -> str:
        """SQLAlchemy connection string for SQLite."""
        return f"sqlite:///{self.database_path}"


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton — parsed once on first access."""
    return Settings()
