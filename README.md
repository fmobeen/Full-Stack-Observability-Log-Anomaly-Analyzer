# Full-Stack Observability & Log Anomaly Analyzer

A Docker Compose application for ingesting microservice logs, exploring service health, and detecting unusual latency, 5xx rates, and request-volume changes.

## Architecture

```mermaid
flowchart LR
  browser["React dashboard / Nginx :5173"]
  keycloak["Keycloak :8180"]
  api["FastAPI :8000<br/>JWT validation + Python anomaly detection"]
  redis["Redis 7<br/>30-second dashboard cache"]
  spring["Spring Boot 4.2.1 / Java 21<br/>ingestion API + concurrent consumers"]
  kafka["Kafka<br/>4 partitions, retries + DLT"]
  mongo["MongoDB 7<br/>raw logs"]
  postgres["PostgreSQL 17<br/>alert history"]
  prometheus["Prometheus :9090"]
  grafana["Grafana :3000"]

  browser -->|PKCE login| keycloak
  browser -->|bearer token /api| api
  api -->|JWT forwarded| spring
  api <--> redis
  api -->|read raw logs| mongo
  spring -->|publish events| kafka
  kafka -->|consume events| spring
  spring -->|persist raw events| mongo
  spring -->|upsert alerts| postgres
  prometheus -->|scrape| api
  prometheus -->|scrape| spring
  grafana -->|query| prometheus
```

The React app authenticates with Keycloak using Authorization Code + PKCE. FastAPI validates the token signature, issuer, expiration, and `log-analyzer-api` audience, then forwards the same bearer token to the Spring resource server. Raw logs remain in MongoDB; Python remains authoritative for anomaly detection, while alert findings are stored in PostgreSQL. Redis caches frequent dashboard reads. Kafka handles ingestion and concurrent event processing.

## Tech stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Recharts, Nginx
- **API and analysis:** Python, FastAPI, pandas, NumPy
- **Ingestion:** Java 21, Spring Boot 4.2.1, Apache Kafka
- **Data:** MongoDB 7, PostgreSQL 17, Redis 7
- **Auth and operations:** Keycloak, Prometheus, Grafana, Docker Compose, GitHub Actions, k6

## Project structure

```text
backend/             FastAPI service, anomaly detection and Python tests
ingestion-service/   Spring Boot ingestion API, Kafka consumers and alert history
frontend/            React dashboard
keycloak/            local realm import
observability/       Prometheus and Grafana configuration
k6/                  dashboard load test
docs/screenshots/    images used below
```

## Run locally with Docker

Prerequisite: Docker Engine/Desktop with the Compose plugin.

```sh
cp .env.example .env
# Set KEYCLOAK_ADMIN_PASSWORD in .env to a unique local password.
docker compose up --build
```

Open the dashboard at <http://localhost:5173>. Keycloak is at <http://localhost:8180>; register a local user at the sign-in screen. Grafana is at <http://localhost:3000> (local read-only viewer), and Prometheus is at <http://localhost:9090>. The API docs are available at <http://localhost:8000/docs>, but API routes require a bearer token. The `.env` file is git-ignored; never use local development credentials in production. MongoDB, PostgreSQL, Keycloak, Prometheus, and Grafana data persist in named volumes. Stop the services with `Ctrl+C` (or `docker compose down`); `docker compose down -v` also removes stored data.

For frontend-only development, run the services with Compose, then run `cd frontend && npm install && npm run dev`; Vite proxies `/api` requests to `localhost:8000`.

This Compose configuration is for local development, not production: Keycloak runs in development mode and PostgreSQL trusts local container connections. Do not expose these services publicly without production-grade identity, network, TLS, and database configuration.

## Features

- Upload `.json` (one record or an array) and `.ndjson` logs. Uploads are UTF-8, limited to 10 MB / 50,000 records, and validated as a complete batch before insertion.
- Generate synthetic traffic for `auth-service`, `gateway-api`, `geocoding-service`, and `billing-worker`; simulation request parameters control duration, baseline requests per minute, anomaly probability, and an optional seed.
- Dashboard KPI cards, one-minute latency chart with anomaly markers, per-service HTTP status distribution, service filter, and anomaly/raw-log explorer.
- Anomaly candidates are flagged when an absolute Z-score exceeds 2.5, or when the bucket's 5xx ratio is greater than 5%. Z-scores use rolling prior buckets (five-minute window; expanding history during warm-up). A warning is raised for a candidate, and large deviations (absolute Z-score at least 4) or error rates of at least 20% are critical.
- The frontend and backend expose health routes at `/health`.
- Keycloak issues signed JWTs; React uses PKCE without a client secret, and both API services validate tokens against Keycloak's JWKS. The local realm permits user registration for development.
- Prometheus scrapes Spring Actuator and FastAPI metrics. The provisioned Grafana dashboard shows event throughput, ingestion P95 latency, Kafka consumer lag, and processing/API errors. Grafana is exposed only on loopback with anonymous Viewer access; Prometheus is also loopback-only.

## Dashboard screenshots

### Authenticated service overview

Current local dashboard after a synthetic traffic run, showing the authenticated user, service filter, KPI cards, latency anomalies, and HTTP status distribution.

![Authenticated dashboard overview](./docs/screenshots/dashboard-overview-authenticated.png)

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

The repository includes [sample_logs.ndjson](./sample_logs.ndjson). Upload it from the authenticated dashboard. Direct API clients must send an access token whose issuer is the local `log-analyzer` realm and whose audience includes `log-analyzer-api`.

## API

Interactive OpenAPI documentation is served at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `GET` | `/metrics` | Prometheus metrics |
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

The Python tests include JWT, Prometheus metrics, cache, and token-forwarding coverage. The Java 21 suite includes Testcontainers integration tests and requires Docker:

```sh
cd ingestion-service
./mvnw --batch-mode --no-transfer-progress test
```

## Continuous integration

[.github/workflows/ci.yml](./.github/workflows/ci.yml) runs on every push and pull request. It runs Python tests, Java 21/Testcontainers tests, the frontend production build, and Compose validation, then builds the backend, ingestion-service, and frontend Linux images without publishing them. The workflow requires no repository secrets.

## k6 dashboard load test

Run from the repository root with the Compose stack up and `TOKEN` set to a valid local Keycloak access token whose audience includes `log-analyzer-api`. The token is passed only as an environment variable; do not save it in the repository.

```sh
docker run --rm \
  -v "$PWD/k6:/scripts:ro" \
  -e BASE_URL=http://host.docker.internal:8000 \
  -e TOKEN="$TOKEN" \
  -e VUS=5 \
  -e DURATION=20s \
  grafana/k6:0.56.0 run /scripts/dashboard.js
```

On native Linux Docker Engine, add `--add-host host.docker.internal:host-gateway` if that hostname is not available by default.

The script requests the summary, anomaly, and service analytics endpoints and fails on non-200 responses. `DASHBOARD_CACHE_ENABLED` defaults to `true`; set it to `false` only for a local uncached comparison.

### Measured cache comparison

Measured locally on 2026-12-28 with Docker Desktop on macOS ARM64 (8 CPUs, 3.8 GiB Docker memory; Docker Engine 29.10.2). Both runs used the same 4,590 raw log records in the same Compose data volume, generated with `duration_minutes=20`, `requests_per_minute=60`, `anomaly_rate=0.15`, and `seed=42`. Each run used 5 k6 virtual users for 20 seconds after one warm-up request per endpoint. The cached run used Redis with the normal 30-second TTL and warm entries. All measured requests succeeded.

| Measurement | Cache disabled | Redis cache enabled |
|---|---:|---:|
| Requests / aggregate throughput | 126 / 5.79 req/s | 570 / 27.83 req/s |
| Overall HTTP P95 | 2,171.36 ms | 24.87 ms |
| Summary endpoint P95 | 2,540.05 ms | 28.12 ms |
| Anomalies endpoint P95 | 2,264.49 ms | 19.93 ms |
| Services endpoint P95 | 8.64 ms | 9.96 ms |
| Failed requests | 0 / 126 | 0 / 570 |

On this local workload, the warm Redis cache reduced aggregate HTTP P95 by 98.9% and increased measured throughput about 4.8×. The small services response was already inexpensive and was about 1.3 ms slower with cache enabled, illustrating that cache serialization and Redis access are not beneficial for every endpoint. These are single-machine development measurements, not production capacity guarantees.

## Configuration

| Environment variable | Default | Description |
|---|---|---|
| `MONGODB_URL` | `mongodb://localhost:27017` | MongoDB connection string |
| `MONGODB_DATABASE` | `observability` | Database name |
| `INGESTION_SERVICE_URL` | `http://localhost:8080` | Spring ingestion service address |
| `REDIS_URL` | `redis://localhost:6379/0` | Dashboard cache address |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed browser origins |
| `KEYCLOAK_ADMIN_PASSWORD` | Required | Local Keycloak bootstrap password; set only in ignored `.env` or runtime environment |
| `KEYCLOAK_ISSUER_URI` | `http://localhost:8180/realms/log-analyzer` | Expected JWT issuer |
| `KEYCLOAK_JWKS_URI` | Internal Keycloak JWKS URL in Compose | Signing keys used by FastAPI |
| `JWT_AUDIENCE` | `log-analyzer-api` | Required JWT audience |
| `DASHBOARD_CACHE_ENABLED` | `true` | Set to `false` for local uncached comparisons; Redis is not connected in this mode |
| `KAFKA_LAG_METRICS_INTERVAL_MS` | `15000` | Kafka consumer lag refresh interval |
| `KAFKA_LAG_METRICS_INITIAL_DELAY_MS` | `10000` | Initial delay before the first lag sample |

For production deployments, use TLS, managed secrets, authenticated databases, restricted CORS/redirect URIs, controlled user registration, and role-based authorization before exposing the APIs publicly.
