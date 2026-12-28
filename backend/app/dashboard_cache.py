import json
import logging
import os
from datetime import datetime
from typing import Any

from fastapi import HTTPException
from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 30
VERSION_KEY = "dashboard:version"
_cache_enabled_setting = os.getenv("DASHBOARD_CACHE_ENABLED", "true").strip().lower()
if _cache_enabled_setting not in {"true", "false"}:
    raise ValueError("DASHBOARD_CACHE_ENABLED must be 'true' or 'false'")
CACHE_ENABLED = _cache_enabled_setting == "true"
_client: Redis | None = None


async def connect_to_redis() -> None:
    global _client
    if not CACHE_ENABLED:
        return
    _client = Redis.from_url(
        os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        decode_responses=True,
    )
    await _client.ping()


async def close_redis_connection() -> None:
    global _client
    client, _client = _client, None
    if client is not None:
        await client.aclose()


def _get_client() -> Redis:
    if _client is None:
        raise RuntimeError("Redis has not been initialized")
    return _client


def _key(scope: str, params: dict[str, Any], version: str) -> str:
    encoded_params = json.dumps(params, sort_keys=True, separators=(",", ":"))
    return f"dashboard:v{version}:{scope}:{encoded_params}"


def _json_default(value: Any) -> str:
    if isinstance(value, datetime):
        serialized = value.isoformat()
        return serialized[:-6] + "Z" if serialized.endswith("+00:00") else serialized
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


async def get_dashboard_cache(scope: str, params: dict[str, Any]) -> Any | None:
    if not CACHE_ENABLED:
        return None
    client = _get_client()
    try:
        version = await client.get(VERSION_KEY) or "0"
        cached = await client.get(_key(scope, params, version))
    except RedisError as error:
        logger.error("Dashboard cache read failed: %s", error)
        raise HTTPException(status_code=503, detail="Dashboard cache is unavailable") from error
    return None if cached is None else json.loads(cached)


async def set_dashboard_cache(scope: str, params: dict[str, Any], value: Any) -> None:
    if not CACHE_ENABLED:
        return
    client = _get_client()
    try:
        version = await client.get(VERSION_KEY) or "0"
        await client.set(
            _key(scope, params, version),
            json.dumps(value, default=_json_default, separators=(",", ":"), allow_nan=False),
            ex=CACHE_TTL_SECONDS,
        )
    except RedisError as error:
        logger.error("Dashboard cache write failed: %s", error)
        raise HTTPException(status_code=503, detail="Dashboard cache is unavailable") from error


async def invalidate_dashboard_cache() -> None:
    if not CACHE_ENABLED:
        return
    try:
        await _get_client().incr(VERSION_KEY)
    except RedisError as error:
        logger.error("Dashboard cache invalidation failed: %s", error)
        raise HTTPException(status_code=503, detail="Dashboard cache is unavailable") from error
