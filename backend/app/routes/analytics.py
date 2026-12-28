from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import require_authenticated_user
from app.database import get_database
from app.dashboard_cache import get_dashboard_cache, set_dashboard_cache
from app.services.anomaly_detector import bucket_metrics, detect_anomalies
from app.services.ingestion_client import IngestionUnavailableError, persist_alert_records

router = APIRouter(
    prefix="/api/analytics",
    tags=["analytics"],
    dependencies=[Depends(require_authenticated_user)],
)
ANALYSIS_LIMIT = 50_000


async def fetch_logs(service_name: str | None = None) -> list[dict[str, Any]]:
    query: dict[str, Any] = {}
    if service_name:
        query["service_name"] = service_name
    cursor = (
        get_database()
        .logs.find(query, {"_id": 0})
        .sort("timestamp", -1)
        .limit(ANALYSIS_LIMIT)
    )
    return await cursor.to_list(length=ANALYSIS_LIMIT)


async def detect_and_persist_alerts(
    records: list[dict[str, Any]],
    access_token: str,
) -> list[dict[str, Any]]:
    alerts = detect_anomalies(records)
    try:
        await persist_alert_records(alerts, access_token)
    except IngestionUnavailableError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    return alerts


@router.get("/summary")
async def get_summary(
    service_name: str | None = None,
    access_token: str = Depends(require_authenticated_user),
) -> dict[str, Any]:
    params = {"service_name": service_name}
    cached = await get_dashboard_cache("analytics:summary", params)
    if cached is not None:
        return cached

    records = await fetch_logs(service_name)
    latencies = np.array([record["latency_ms"] for record in records], dtype=float)
    errors = sum(500 <= record["status_code"] <= 599 for record in records)
    anomalies = await detect_and_persist_alerts(records, access_token)
    status_counts: dict[str, dict[str, int]] = {}
    for record in records:
        service = record["service_name"]
        group = status_counts.setdefault(service, {"2xx": 0, "4xx": 0, "5xx": 0})
        status_class = record["status_code"] // 100
        if status_class == 2:
            group["2xx"] += 1
        elif status_class == 4:
            group["4xx"] += 1
        elif status_class == 5:
            group["5xx"] += 1
    result = {
        "total_requests": len(records),
        "p95_latency_ms": float(np.percentile(latencies, 95)) if len(latencies) else 0,
        "error_rate": errors / len(records) * 100 if records else 0,
        "active_anomalies": len(anomalies),
        "series": bucket_metrics(records),
        "status_distribution": [
            {"service_name": service, **counts}
            for service, counts in sorted(status_counts.items())
        ],
    }
    await set_dashboard_cache("analytics:summary", params, result)
    return result


@router.get("/anomalies")
async def get_anomalies(
    service_name: str | None = None,
    severity: str | None = Query(default=None, pattern="^(WARNING|CRITICAL)$"),
    access_token: str = Depends(require_authenticated_user),
) -> list[dict[str, Any]]:
    params = {"service_name": service_name, "severity": severity}
    cached = await get_dashboard_cache("analytics:anomalies", params)
    if cached is not None:
        return cached

    anomalies = await detect_and_persist_alerts(
        await fetch_logs(service_name),
        access_token,
    )
    if severity:
        anomalies = [item for item in anomalies if item["severity"] == severity]
    await set_dashboard_cache("analytics:anomalies", params, anomalies)
    return anomalies


@router.get("/services")
async def get_services() -> list[str]:
    cached = await get_dashboard_cache("analytics:services", {})
    if cached is not None:
        return cached
    services = sorted(await get_database().logs.distinct("service_name"))
    await set_dashboard_cache("analytics:services", {}, services)
    return services
