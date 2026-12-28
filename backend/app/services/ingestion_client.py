import logging
import os
from typing import Any

import httpx
from fastapi.encoders import jsonable_encoder

logger = logging.getLogger(__name__)


class IngestionUnavailableError(Exception):
    """Raised when the Java ingestion service rejects or cannot accept a request."""

    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


async def publish_log_events(records: list[dict[str, Any]], access_token: str) -> int:
    base_url = os.getenv("INGESTION_SERVICE_URL", "http://localhost:8080").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
            response = await client.post(
                f"{base_url}/internal/log-events",
                json=records,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
    except httpx.TimeoutException as error:
        logger.warning("Java ingestion service timed out")
        raise IngestionUnavailableError("Log ingestion timed out") from error
    except httpx.RequestError as error:
        logger.warning("Java ingestion service is unavailable: %s", error)
        raise IngestionUnavailableError("Log ingestion service is unavailable") from error
    except httpx.HTTPStatusError as error:
        status_code = error.response.status_code
        logger.warning("Java ingestion service returned HTTP %s", status_code)
        raise IngestionUnavailableError(
            f"Log ingestion service returned HTTP {status_code}",
            status_code=status_code if 400 <= status_code < 500 else 503,
        ) from error

    try:
        result = response.json()
    except ValueError as error:
        raise IngestionUnavailableError("Log ingestion service returned invalid JSON") from error
    if not isinstance(result, dict) or result.get("inserted") != len(records):
        raise IngestionUnavailableError("Log ingestion service returned an unexpected response")
    return len(records)


async def persist_alert_records(alerts: list[dict[str, Any]], access_token: str) -> int:
    if not alerts:
        return 0

    base_url = os.getenv("INGESTION_SERVICE_URL", "http://localhost:8080").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
            response = await client.post(
                f"{base_url}/internal/alerts",
                json=jsonable_encoder(alerts),
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
    except httpx.TimeoutException as error:
        logger.warning("Java alert persistence timed out")
        raise IngestionUnavailableError("Alert persistence timed out") from error
    except httpx.RequestError as error:
        logger.warning("Java alert persistence service is unavailable: %s", error)
        raise IngestionUnavailableError("Alert persistence service is unavailable") from error
    except httpx.HTTPStatusError as error:
        status_code = error.response.status_code
        logger.warning("Java alert persistence returned HTTP %s", status_code)
        raise IngestionUnavailableError(
            f"Alert persistence returned HTTP {status_code}",
            status_code=status_code if 400 <= status_code < 500 else 503,
        ) from error

    try:
        result = response.json()
    except ValueError as error:
        raise IngestionUnavailableError("Alert persistence returned invalid JSON") from error
    if not isinstance(result, dict) or result.get("persisted") != len(alerts):
        raise IngestionUnavailableError("Alert persistence returned an unexpected response")
    return len(alerts)
