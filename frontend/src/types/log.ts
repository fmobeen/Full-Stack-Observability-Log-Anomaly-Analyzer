export interface LogRecord {
  timestamp: string;
  service_name: string;
  endpoint: string;
  status_code: number;
  latency_ms: number;
  trace_id: string;
  message: string;
}

export type AnomalyMetric = "latency_ms" | "5xx_error_rate" | "request_volume";
export type Severity = "WARNING" | "CRITICAL";

export interface Anomaly {
  timestamp: string;
  service_name: string;
  metric: AnomalyMetric;
  value: number;
  z_score: number;
  severity: Severity;
  summary: string;
  trace_ids: string[];
}

export interface TimeSeriesPoint {
  timestamp: string;
  service_name: string;
  latency_ms: number;
  request_volume: number;
  errors: number;
}

export interface StatusDistribution {
  service_name: string;
  "2xx": number;
  "4xx": number;
  "5xx": number;
}

export interface AnalyticsSummary {
  total_requests: number;
  p95_latency_ms: number;
  error_rate: number;
  active_anomalies: number;
  series: TimeSeriesPoint[];
  status_distribution: StatusDistribution[];
}
