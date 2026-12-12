from datetime import datetime, timedelta, timezone

from app.services.anomaly_detector import detect_anomalies


def make_logs(latencies: list[float], statuses: list[int] | None = None):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    statuses = statuses or [200] * len(latencies)
    return [
        {
            "timestamp": start + timedelta(minutes=index),
            "service_name": "gateway-api",
            "status_code": statuses[index],
            "latency_ms": latency,
            "trace_id": f"trace-{index}",
        }
        for index, latency in enumerate(latencies)
    ]


def test_detects_latency_spike_with_trace_ids():
    logs = make_logs([100, 102, 98, 101, 99, 900])
    anomalies = detect_anomalies(logs)

    assert any(item["metric"] == "latency_ms" for item in anomalies)
    latency_alert = next(item for item in anomalies if item["metric"] == "latency_ms")
    assert latency_alert["service_name"] == "gateway-api"
    assert "trace-5" in latency_alert["trace_ids"]
    assert latency_alert["z_score"] > 2.5


def test_flags_5xx_rate_above_five_percent():
    logs = make_logs([100] * 10, [200] * 8 + [500, 503])
    start = logs[0]["timestamp"]
    for index, record in enumerate(logs):
        record["timestamp"] = start + timedelta(seconds=index * 5)

    anomalies = detect_anomalies(logs)

    error_alerts = [item for item in anomalies if item["metric"] == "5xx_error_rate"]
    assert error_alerts
    assert error_alerts[0]["severity"] in {"WARNING", "CRITICAL"}
    assert len(error_alerts[0]["trace_ids"]) == 10


def test_detects_request_volume_surge():
    logs = []
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for minute, count in enumerate([5, 5, 6, 5, 5, 24]):
        logs.extend(
            {
                "timestamp": start + timedelta(minutes=minute, seconds=index),
                "service_name": "gateway-api",
                "status_code": 200,
                "latency_ms": 100,
                "trace_id": f"{minute}-{index}",
            }
            for index in range(count)
        )

    anomalies = detect_anomalies(logs)

    assert any(item["metric"] == "request_volume" for item in anomalies)


def test_empty_input_produces_no_anomalies():
    assert detect_anomalies([]) == []
