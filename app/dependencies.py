"""
Shared FastAPI dependencies (Redis client, etc.).
"""

from __future__ import annotations

import logging

import redis

from app.config import get_settings

logger = logging.getLogger(__name__)

_redis_client = None


def get_redis():
    """
    FastAPI dependency — returns a Redis client or None if unavailable.

    Services degrade gracefully when Redis is down (cache misses only).
    """
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        try:
            _redis_client = redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=2,
            )
            _redis_client.ping()
            logger.info("Connected to Redis at %s", settings.redis_url)
        except Exception as e:
            logger.warning("Redis unavailable (%s) — running without cache", e)
            _redis_client = None

    return _redis_client
