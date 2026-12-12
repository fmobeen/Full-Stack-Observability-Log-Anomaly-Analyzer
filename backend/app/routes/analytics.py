from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
from fastapi import APIRouter, Query

from app.database import get_database
from app.services.anomaly_detector import bucket_metrics, detect_anomalies

router = APIRouter(prefix="/api/analytics", tags=["analytics"])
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


@router.get("/summary")
async def get_summary(service_name: str | None = None) -> dict[str, Any]:
    records = await fetch_logs(service_name)
    latencies = np.array([record["latency_ms"] for record in records], dtype=float)
    errors = sum(500 <= record["status_code"] <= 599 for record in records)
    anomalies = detect_anomalies(records)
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
    return {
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


@router.get("/anomalies")
async def get_anomalies(
    service_name: str | None = None,
    severity: str | None = Query(default=None, pattern="^(WARNING|CRITICAL)$"),
) -> list[dict[str, Any]]:
    anomalies = detect_anomalies(await fetch_logs(service_name))
    if severity:
        anomalies = [item for item in anomalies if item["severity"] == severity]
    return anomalies


@router.get("/services")
async def get_services() -> list[str]:
    services = await get_database().logs.distinct("service_name")
    return sorted(services)
