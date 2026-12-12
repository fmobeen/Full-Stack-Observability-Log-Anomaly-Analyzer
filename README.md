# Full-Stack Observability & Log Anomaly Analyzer

A Docker Compose application for ingesting microservice logs, exploring service health, and detecting unusual latency, 5xx rates, and request-volume changes.

## Architecture

```text
Browser (React + TypeScript + Vite build + Tailwind + Recharts)
  └── Nginx :5173 ── /api/* proxy ── FastAPI :8000
                                      ├── Motor async MongoDB driver
                                      └── Pandas + NumPy anomaly detection
MongoDB 7 :27017 (persistent named volume)
```

The API stores validated log events in MongoDB. Analytics loads up to the latest 50,000 matching events, resamples events into one-minute buckets per service, and compares each bucket against the preceding rolling history. Anomaly analysis is computed when requested rather than persisted as a separate collection.

## Run locally with Docker

Prerequisite: Docker Engine/Desktop with the Compose plugin.

```sh
docker compose up --build
```

Open the dashboard at <http://localhost:5173>. The API docs are available at <http://localhost:8000/docs>. MongoDB data persists in the `mongo_data` volume. Stop the services with `Ctrl+C` (or `docker compose down`); `docker compose down -v` also removes stored data.

For frontend-only development, run the API and MongoDB with Compose, then run `cd frontend && npm install && npm run dev`; Vite proxies `/api` requests to `localhost:8000`.

## Features

- Upload `.json` (one record or an array) and `.ndjson` logs. Uploads are UTF-8, limited to 10 MB / 50,000 records, and validated as a complete batch before insertion.
- Generate synthetic traffic for `auth-service`, `gateway-api`, `geocoding-service`, and `billing-worker`; simulation request parameters control duration, baseline requests per minute, anomaly probability, and an optional seed.
- Dashboard KPI cards, one-minute latency chart with anomaly markers, per-service HTTP status distribution, service filter, and anomaly/raw-log explorer.
- Anomaly candidates are flagged when an absolute Z-score exceeds 2.5, or when the bucket's 5xx ratio is greater than 5%. Z-scores use rolling prior buckets (five-minute window; expanding history during warm-up). A warning is raised for a candidate, and large deviations (absolute Z-score at least 4) or error rates of at least 20% are critical.
- The frontend and backend expose health routes at `/health`.

## Dashboard screenshots

### Service overview

KPI cards, latency over time, and HTTP status distribution across services.

![Dashboard overview](./docs/screenshots/dashboard-overview.png)

### HTTP status distribution

Hover over a service to inspect its 2xx, 4xx, and 5xx response counts.

![HTTP status distribution chart](./docs/screenshots/status-distribution.png)

### Service filter

Choose a service to focus the dashboard on its traffic and anomalies.

![Service filter dropdown](./docs/screenshots/service-filter.png)

### Event explorer

Review detected anomalies, severity, Z-scores, trace IDs, or recent logs.

![Anomaly event explorer](./docs/screenshots/event-explorer.png)

## Log format

All records require a timezone-aware ISO-8601 timestamp and the fields below. `message` may be an empty string.

```json
{
  "timestamp": "2026-12-11T20:06:33Z",
  "service_name": "gateway-api",
  "endpoint": "/api/search",
  "status_code": 503,
  "latency_ms": 1460.0,
  "trace_id": "abc123",
  "message": "Upstream timeout"
}
```

The repository includes [sample_logs.ndjson](./sample_logs.ndjson). Upload it from the dashboard or:

```sh
curl -F 'file=@sample_logs.ndjson' http://localhost:8000/api/logs/upload
```

## API

Interactive OpenAPI documentation is served at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `POST` | `/api/logs/upload` | Multipart upload with field `file`, `.json` or `.ndjson` |
| `POST` | `/api/logs/simulate` | Generate events and insert them |
| `GET` | `/api/logs?service_name=...&limit=100` | Retrieve newest logs (`limit`: 1–1000) |
| `GET` | `/api/analytics/summary?service_name=...` | KPIs, chart buckets and status distribution |
| `GET` | `/api/analytics/anomalies?service_name=...&severity=WARNING` | Detected anomalies (`severity`: `WARNING` or `CRITICAL`) |
| `GET` | `/api/analytics/services` | Services present in stored logs |

Simulation accepts optional JSON:

```json
{
  "duration_minutes": 30,
  "requests_per_minute": 30,
  "anomaly_rate": 0.08,
  "seed": 42
}
```

Limits: `duration_minutes` 5–240, `requests_per_minute` 1–1000, and `anomaly_rate` 0–0.5. To bound generated data, `duration_minutes × requests_per_minute × 4` must not exceed 40,000. `seed` is optional and makes the generated traffic reproducible. Responses from the upload and simulation endpoints include the number of inserted records.

## Tests

```sh
cd backend
python -m pip install -r requirements.txt
python -m pytest
```

The detector tests exercise latency-spike Z-scores, the high-5xx-rate threshold, affected traces, and empty input. They do not require a running MongoDB instance.

## Configuration

| Environment variable | Default | Description |
|---|---|---|
| `MONGODB_URL` | `mongodb://localhost:27017` | MongoDB connection string |
| `MONGODB_DATABASE` | `observability` | Database name |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed browser origins |

For production deployments, set a MongoDB URI with authentication/TLS, restrict CORS to trusted origins, terminate TLS at the ingress or reverse proxy, and apply your organization's authentication and authorization policy before exposing the API publicly.
