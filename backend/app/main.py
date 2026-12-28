import os
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app.database import close_mongo_connection, connect_to_mongo
from app.dashboard_cache import close_redis_connection, connect_to_redis
from app.routes import analytics, logs

http_requests = Counter(
    "http_requests_total",
    "HTTP requests processed by the FastAPI service",
    ("handler", "method", "status"),
)
http_request_duration = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ("handler", "method"),
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        await connect_to_mongo()
        await connect_to_redis()
        yield
    finally:
        try:
            await close_redis_connection()
        finally:
            await close_mongo_connection()


app = FastAPI(
    title="Observability & Log Anomaly Analyzer",
    version="1.0.0",
    description="Microservice log ingestion, analytics, and anomaly detection.",
    lifespan=lifespan,
)
origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.middleware("http")
async def record_http_metrics(request: Request, call_next):
    started_at = perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        handler = getattr(route, "path", "unmatched")
        http_requests.labels(handler, request.method, str(status_code)).inc()
        http_request_duration.labels(handler, request.method).observe(perf_counter() - started_at)


app.include_router(logs.router)
app.include_router(analytics.router)


@app.get("/metrics", include_in_schema=False)
async def metrics() -> Response:
    return Response(content=generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
