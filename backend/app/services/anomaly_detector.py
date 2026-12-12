from typing import Any

import numpy as np
import pandas as pd


METRICS = ("latency_ms", "5xx_error_rate", "request_volume")


def detect_anomalies(
    records: list[dict[str, Any]], threshold: float = 2.5, window: int = 5
) -> list[dict[str, Any]]:
    """Detect anomalous one-minute service buckets against prior observations."""
    if not records:
        return []

    frame = pd.DataFrame(records)
    required = {"timestamp", "service_name", "status_code", "latency_ms"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing log fields: {', '.join(sorted(missing))}")

    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
    frame["status_code"] = pd.to_numeric(frame["status_code"], errors="coerce")
    frame["latency_ms"] = pd.to_numeric(frame["latency_ms"], errors="coerce")
    if "trace_id" not in frame:
        frame["trace_id"] = ""
    frame = frame.dropna(subset=["timestamp", "service_name", "status_code", "latency_ms"])
    if frame.empty:
        return []

    frame["is_5xx"] = frame["status_code"].between(500, 599).astype(float)
    frame = frame.set_index("timestamp")
    anomalies: list[dict[str, Any]] = []

    for service_name, service_logs in frame.groupby("service_name"):
        buckets = service_logs.resample("1min").agg(
            latency_ms=("latency_ms", "mean"),
            error_count=("is_5xx", "sum"),
            request_volume=("status_code", "count"),
        )
        buckets["5xx_error_rate"] = buckets["error_count"] / buckets["request_volume"]
        trace_groups = service_logs["trace_id"].groupby(
            pd.Grouper(freq="1min")
        ).agg(lambda values: list(values.dropna().astype(str).unique())[:20])

        for metric in METRICS:
            series = buckets[metric].astype(float)
            history = series.shift(1)
            rolling_mean = history.rolling(window=window, min_periods=3).mean()
            rolling_std = history.rolling(window=window, min_periods=3).std(ddof=0)
            # Use all earlier buckets until a full rolling window is available.
            expanding_mean = history.expanding(min_periods=2).mean()
            expanding_std = history.expanding(min_periods=2).std(ddof=0)
            mean = rolling_mean.fillna(expanding_mean)
            std = rolling_std.fillna(expanding_std)
            z_scores = ((series - mean) / std.replace(0, np.nan)).replace(
                [np.inf, -np.inf], np.nan
            )
            z_scores = z_scores.fillna(0.0)
            flagged = (z_scores.abs() > threshold) | (
                (metric == "5xx_error_rate") & (series > 0.05)
            )

            for timestamp in buckets.index[flagged]:
                value = float(series.loc[timestamp])
                z_score = float(z_scores.loc[timestamp])
                critical = abs(z_score) >= 4 or (
                    metric == "5xx_error_rate" and value >= 0.2
                )
                label = {
                    "latency_ms": "latency spike",
                    "5xx_error_rate": "elevated 5xx error rate",
                    "request_volume": "request-volume surge",
                }[metric]
                anomalies.append(
                    {
                        "timestamp": timestamp.to_pydatetime(),
                        "service_name": str(service_name),
                        "metric": metric,
                        "value": value,
                        "z_score": z_score,
                        "severity": "CRITICAL" if critical else "WARNING",
                        "summary": f"{label} detected for {service_name}",
                        "trace_ids": trace_groups.get(timestamp, []),
                    }
                )

    return sorted(anomalies, key=lambda item: item["timestamp"], reverse=True)


def bucket_metrics(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return minute-level latency, traffic and status counts for charting."""
    if not records:
        return []
    frame = pd.DataFrame(records)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
    frame["latency_ms"] = pd.to_numeric(frame["latency_ms"], errors="coerce")
    frame["status_code"] = pd.to_numeric(frame["status_code"], errors="coerce")
    frame = frame.dropna(subset=["timestamp", "latency_ms", "status_code"])
    if frame.empty:
        return []
    frame["status_class"] = frame["status_code"].floordiv(100).astype(int)
    grouped = frame.set_index("timestamp").groupby("service_name")
    result = []
    for service, subset in grouped:
        minutes = subset.resample("1min").agg(
            latency_ms=("latency_ms", "mean"),
            request_volume=("status_code", "count"),
            errors=("status_code", lambda values: int(values.ge(500).sum())),
        )
        for timestamp, row in minutes.iterrows():
            result.append(
                {
                    "timestamp": timestamp.isoformat(),
                    "service_name": str(service),
                    "latency_ms": float(row["latency_ms"]),
                    "request_volume": int(row["request_volume"]),
                    "errors": int(row["errors"]),
                }
            )
    return sorted(result, key=lambda item: item["timestamp"])
