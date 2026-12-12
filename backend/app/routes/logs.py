import json
import random
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import ValidationError

from app.database import get_database
from app.models import LogRecord, SimulationRequest

router = APIRouter(prefix="/api/logs", tags=["logs"])
SERVICES = ("auth-service", "gateway-api", "geocoding-service", "billing-worker")
ENDPOINTS = {
    "auth-service": ("/api/auth/login", "/api/auth/refresh"),
    "gateway-api": ("/api/search", "/api/health", "/api/routes"),
    "geocoding-service": ("/v1/geocode", "/v1/reverse"),
    "billing-worker": ("/jobs/invoice", "/jobs/reconcile"),
}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_RECORDS = 50_000


def parse_log_file(content: bytes, filename: str) -> list[dict[str, Any]]:
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds the 10 MB limit")
    try:
        text = content.decode("utf-8-sig")
        if filename.lower().endswith(".json"):
            parsed = json.loads(text)
            records = parsed if isinstance(parsed, list) else [parsed]
        elif filename.lower().endswith(".ndjson"):
            records = [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            raise HTTPException(status_code=415, detail="Upload a .json or .ndjson file")
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {error}") from error
    if not isinstance(records, list) or not records:
        raise HTTPException(status_code=400, detail="The file contains no log records")
    if len(records) > MAX_RECORDS:
        raise HTTPException(status_code=413, detail="File exceeds the 50,000 record limit")
    return records


@router.post("/upload")
async def upload_logs(file: UploadFile = File(...)) -> dict[str, int]:
    records = parse_log_file(await file.read(MAX_UPLOAD_BYTES + 1), file.filename or "")
    try:
        validated = [LogRecord.model_validate(record) for record in records]
    except ValidationError as error:
        raise HTTPException(status_code=422, detail=error.errors()) from error
    payload = [record.model_dump(mode="python") for record in validated]
    result = await get_database().logs.insert_many(payload, ordered=True)
    return {"inserted": len(result.inserted_ids)}


@router.post("/simulate")
async def simulate_traffic(request: SimulationRequest) -> dict[str, int]:
    rng = random.Random(request.seed)
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    records: list[dict[str, Any]] = []
    for minute in range(request.duration_minutes):
        timestamp = now - timedelta(minutes=request.duration_minutes - minute - 1)
        anomaly_minute = request.duration_minutes // 2
        for service in SERVICES:
            count = max(1, int(rng.gauss(request.requests_per_minute, request.requests_per_minute * 0.12)))
            surge = minute == anomaly_minute and rng.random() < request.anomaly_rate
            if surge:
                count *= 4
            for _ in range(count):
                injected = minute == anomaly_minute and rng.random() < request.anomaly_rate
                status = rng.choices([200, 201, 400, 404, 500, 503], [75, 8, 5, 3, 7, 2])[0]
                if injected and rng.random() < 0.55:
                    status = rng.choice([500, 503])
                latency = max(2, rng.gauss(120, 35))
                if injected and rng.random() < 0.65:
                    latency += rng.uniform(500, 1800)
                records.append(
                    {
                        "timestamp": timestamp + timedelta(seconds=rng.randrange(60)),
                        "service_name": service,
                        "endpoint": rng.choice(ENDPOINTS[service]),
                        "status_code": status,
                        "latency_ms": round(latency, 2),
                        "trace_id": f"{rng.getrandbits(128):032x}",
                        "message": "Simulated elevated latency" if injected else "Request completed",
                    }
                )
    if records:
        await get_database().logs.insert_many(records, ordered=False)
    return {"inserted": len(records)}


@router.get("")
async def list_logs(
    service_name: str | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
) -> list[dict[str, Any]]:
    query = {"service_name": service_name} if service_name else {}
    cursor = get_database().logs.find(query, {"_id": 0}).sort("timestamp", -1).limit(limit)
    return await cursor.to_list(length=limit)
