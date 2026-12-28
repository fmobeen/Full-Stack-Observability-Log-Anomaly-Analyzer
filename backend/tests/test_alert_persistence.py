from datetime import datetime, timezone

import httpx
import pytest

from app.routes import analytics
from app.services.ingestion_client import persist_alert_records


@pytest.mark.asyncio
async def test_anomaly_endpoint_persists_python_detector_results(monkeypatch):
    alerts = [
        {
            "timestamp": "2026-12-11T20:06:00Z",
            "service_name": "gateway-api",
            "metric": "5xx_error_rate",
            "value": 0.2,
            "z_score": 3.1,
            "severity": "CRITICAL",
            "summary": "elevated 5xx error rate detected for gateway-api",
            "trace_ids": ["trace-123"],
        }
    ]
    persisted: list[dict[str, object]] = []

    async def fetch_logs(service_name: str | None = None) -> list[dict[str, object]]:
        return []

    async def persist_alert_records(records: list[dict[str, object]], access_token: str) -> int:
        assert access_token == "signed-test-token"
        persisted.extend(records)
        return len(records)

    async def cache_miss(scope: str, params: dict[str, object]):
        return None

    async def cache_write(scope: str, params: dict[str, object], value: object) -> None:
        return None

    monkeypatch.setattr(analytics, "fetch_logs", fetch_logs)
    monkeypatch.setattr(analytics, "detect_anomalies", lambda _: alerts)
    monkeypatch.setattr(analytics, "persist_alert_records", persist_alert_records)
    monkeypatch.setattr(analytics, "get_dashboard_cache", cache_miss)
    monkeypatch.setattr(analytics, "set_dashboard_cache", cache_write)

    result = await analytics.get_anomalies(
        service_name=None,
        severity=None,
        access_token="signed-test-token",
    )

    assert result == alerts
    assert persisted == alerts


@pytest.mark.asyncio
async def test_alert_persistence_serializes_detector_timestamps(monkeypatch):
    class JsonResponseClient:
        def __init__(self, **_: object):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_: object) -> None:
            pass

        async def post(self, url: str, json: list[dict[str, object]], headers: dict[str, str]):
            assert url.endswith("/internal/alerts")
            assert headers == {"Authorization": "Bearer signed-test-token"}
            assert isinstance(json[0]["timestamp"], str)
            request = httpx.Request("POST", url)
            return httpx.Response(200, json={"persisted": len(json)}, request=request)

    monkeypatch.setattr("app.services.ingestion_client.httpx.AsyncClient", JsonResponseClient)

    persisted = await persist_alert_records(
        [
            {
                "timestamp": datetime(2026, 12, 11, 20, 6, tzinfo=timezone.utc),
                "service_name": "gateway-api",
                "metric": "5xx_error_rate",
                "value": 0.2,
                "z_score": 3.1,
                "severity": "CRITICAL",
                "summary": "elevated 5xx error rate detected for gateway-api",
                "trace_ids": ["trace-123"],
            }
        ],
        access_token="signed-test-token",
    )

    assert persisted == 1
