from datetime import datetime, timezone

import pytest

from app import dashboard_cache
from app.routes import analytics


class MemoryRedis:
    def __init__(self):
        self.values: dict[str, str] = {}
        self.ttls: dict[str, int] = {}

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def set(self, key: str, value: str, ex: int) -> None:
        self.values[key] = value
        self.ttls[key] = ex

    async def incr(self, key: str) -> int:
        self.values[key] = str(int(self.values.get(key, "0")) + 1)
        return int(self.values[key])


@pytest.mark.asyncio
async def test_dashboard_cache_expires_and_invalidates_by_version(monkeypatch):
    memory_redis = MemoryRedis()
    monkeypatch.setattr(dashboard_cache, "_client", memory_redis)
    result = {"total_requests": 42}

    await dashboard_cache.set_dashboard_cache("analytics:summary", {}, result)

    assert await dashboard_cache.get_dashboard_cache("analytics:summary", {}) == result
    cache_keys = [key for key in memory_redis.ttls if key.startswith("dashboard:v")]
    assert len(cache_keys) == 1
    assert memory_redis.ttls[cache_keys[0]] == dashboard_cache.CACHE_TTL_SECONDS

    await dashboard_cache.invalidate_dashboard_cache()

    assert await dashboard_cache.get_dashboard_cache("analytics:summary", {}) is None


@pytest.mark.asyncio
async def test_dashboard_cache_preserves_utc_timestamp_wire_format(monkeypatch):
    monkeypatch.setattr(dashboard_cache, "_client", MemoryRedis())
    result = {"timestamp": datetime(2026, 12, 11, 20, 6, tzinfo=timezone.utc)}

    await dashboard_cache.set_dashboard_cache("analytics:anomalies", {}, result)

    assert await dashboard_cache.get_dashboard_cache("analytics:anomalies", {}) == {
        "timestamp": "2026-12-11T20:06:00Z"
    }


@pytest.mark.asyncio
async def test_disabled_dashboard_cache_does_not_require_redis(monkeypatch):
    monkeypatch.setattr(dashboard_cache, "CACHE_ENABLED", False)
    monkeypatch.setattr(dashboard_cache, "_client", None)

    await dashboard_cache.connect_to_redis()
    assert await dashboard_cache.get_dashboard_cache("analytics:summary", {}) is None
    await dashboard_cache.set_dashboard_cache("analytics:summary", {}, {"total_requests": 42})
    await dashboard_cache.invalidate_dashboard_cache()

    assert dashboard_cache._client is None


@pytest.mark.asyncio
async def test_cached_anomaly_response_skips_detector(monkeypatch):
    cached = [{"service_name": "gateway-api", "metric": "5xx_error_rate"}]

    async def cache_hit(scope: str, params: dict[str, object]):
        assert scope == "analytics:anomalies"
        assert params == {"service_name": "gateway-api", "severity": None}
        return cached

    monkeypatch.setattr(analytics, "get_dashboard_cache", cache_hit)
    monkeypatch.setattr(
        analytics,
        "fetch_logs",
        lambda *_: pytest.fail("cache hit should skip the MongoDB query"),
    )

    assert await analytics.get_anomalies(
        "gateway-api",
        None,
        access_token="signed-test-token",
    ) == cached
