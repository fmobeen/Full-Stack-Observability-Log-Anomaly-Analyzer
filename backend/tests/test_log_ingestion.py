import json
from io import BytesIO
from uuid import UUID

import httpx
import pytest
from fastapi import HTTPException, UploadFile

from app.models import SimulationRequest
from app.routes import logs
from app.services.ingestion_client import IngestionUnavailableError, publish_log_events


@pytest.fixture(autouse=True)
def bypass_dashboard_cache_for_log_route_tests(monkeypatch):
    async def invalidate() -> None:
        return None

    monkeypatch.setattr(logs, "invalidate_dashboard_cache", invalidate)


def make_log_record(event_id: str | None = None) -> dict[str, object]:
    record: dict[str, object] = {
        "timestamp": "2026-12-11T20:06:33Z",
        "service_name": "gateway-api",
        "endpoint": "/api/search",
        "status_code": 503,
        "latency_ms": 1460.0,
        "trace_id": "trace-123",
        "message": "Upstream timeout",
    }
    if event_id is not None:
        record["event_id"] = event_id
    return record


@pytest.mark.asyncio
async def test_upload_forwards_validated_events_with_stable_ids(monkeypatch):
    published: list[dict[str, object]] = []

    async def publish(records: list[dict[str, object]], access_token: str) -> int:
        assert access_token == "signed-test-token"
        published.extend(records)
        return len(records)

    monkeypatch.setattr(logs, "publish_log_events", publish)
    upload = UploadFile(
        file=BytesIO(json.dumps(make_log_record()).encode()),
        filename="logs.json",
    )

    result = await logs.upload_logs(upload, access_token="signed-test-token")

    assert result == {"inserted": 1}
    event_id = published[0]["event_id"]
    assert isinstance(event_id, str)
    assert UUID(event_id)


@pytest.mark.asyncio
async def test_upload_preserves_a_caller_supplied_event_id(monkeypatch):
    event_id = "6c9e92d2-f85f-4dbd-8e14-79f24c9fd6a6"
    published: list[dict[str, object]] = []

    async def publish(records: list[dict[str, object]], access_token: str) -> int:
        assert access_token == "signed-test-token"
        published.extend(records)
        return len(records)

    monkeypatch.setattr(logs, "publish_log_events", publish)
    upload = UploadFile(
        file=BytesIO(json.dumps(make_log_record(event_id)).encode()),
        filename="logs.json",
    )

    await logs.upload_logs(upload, access_token="signed-test-token")

    assert published[0]["event_id"] == event_id


@pytest.mark.asyncio
async def test_simulation_assigns_unique_ids_and_forwards_events(monkeypatch):
    published: list[dict[str, object]] = []

    async def publish(records: list[dict[str, object]], access_token: str) -> int:
        assert access_token == "signed-test-token"
        published.extend(records)
        return len(records)

    monkeypatch.setattr(logs, "publish_log_events", publish)

    result = await logs.simulate_traffic(
        SimulationRequest(
            duration_minutes=5,
            requests_per_minute=1,
            anomaly_rate=0,
            seed=42,
        ),
        access_token="signed-test-token",
    )

    event_ids = [record["event_id"] for record in published]
    assert result == {"inserted": 20}
    assert len(set(event_ids)) == 20


@pytest.mark.asyncio
async def test_ingestion_service_failure_is_returned_as_service_unavailable(monkeypatch):
    async def fail_to_publish(_: list[dict[str, object]], __: str) -> int:
        raise IngestionUnavailableError("Log ingestion timed out")

    monkeypatch.setattr(logs, "publish_log_events", fail_to_publish)

    with pytest.raises(HTTPException) as error:
        await logs.enqueue_log_events([make_log_record()], "signed-test-token")

    assert error.value.status_code == 503
    assert error.value.detail == "Log ingestion timed out"


@pytest.mark.asyncio
async def test_ingestion_client_preserves_java_client_error_status(monkeypatch):
    class ErrorResponseClient:
        def __init__(self, **_: object):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_: object) -> None:
            pass

        async def post(self, url: str, json: list[dict[str, object]], headers: dict[str, str]):
            assert headers == {"Authorization": "Bearer signed-test-token"}
            request = httpx.Request("POST", url)
            response = httpx.Response(422, request=request)
            response.raise_for_status()
            return response

    monkeypatch.setattr("app.services.ingestion_client.httpx.AsyncClient", ErrorResponseClient)

    with pytest.raises(IngestionUnavailableError) as error:
        await publish_log_events([make_log_record()], "signed-test-token")

    assert error.value.status_code == 422


@pytest.mark.asyncio
async def test_log_route_preserves_ingestion_client_error_status(monkeypatch):
    async def reject_records(_: list[dict[str, object]], __: str) -> int:
        raise IngestionUnavailableError("Invalid event batch", status_code=422)

    monkeypatch.setattr(logs, "publish_log_events", reject_records)

    with pytest.raises(HTTPException) as error:
        await logs.enqueue_log_events([make_log_record()], "signed-test-token")

    assert error.value.status_code == 422
