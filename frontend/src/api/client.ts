import type { AnalyticsSummary, Anomaly, LogRecord } from "../types/log";
import { getAccessToken } from "../auth/keycloak";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const accessToken = await getAccessToken();
  const headers = new Headers(init?.headers);
  headers.set("Authorization", `Bearer ${accessToken}`);
  const response = await fetch(url, { ...init, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: unknown } | null;
    const detail = typeof body?.detail === "string" ? body.detail : response.statusText;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  summary: (service?: string) =>
    request<AnalyticsSummary>(`/api/analytics/summary${service ? `?service_name=${encodeURIComponent(service)}` : ""}`),
  anomalies: (service?: string) =>
    request<Anomaly[]>(`/api/analytics/anomalies${service ? `?service_name=${encodeURIComponent(service)}` : ""}`),
  logs: (service?: string) =>
    request<LogRecord[]>(`/api/logs?limit=100${service ? `&service_name=${encodeURIComponent(service)}` : ""}`),
  services: () => request<string[]>("/api/analytics/services"),
  upload: async (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<{ inserted: number }>("/api/logs/upload", { method: "POST", body });
  },
  simulate: () =>
    request<{ inserted: number }>("/api/logs/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ duration_minutes: 30, requests_per_minute: 30, anomaly_rate: 0.12 })
    })
};
