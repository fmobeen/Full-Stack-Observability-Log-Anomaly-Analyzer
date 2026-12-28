from fastapi.testclient import TestClient

from app.main import app


def test_http_metrics_cover_requests_with_route_templates():
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    metrics = client.get("/metrics")

    assert metrics.status_code == 200
    assert 'http_requests_total{handler="/health",method="GET",status="200"}' in metrics.text
    assert 'http_request_duration_seconds_bucket{handler="/health"' in metrics.text
