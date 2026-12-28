import http from "k6/http";
import { check, sleep } from "k6";
import { Trend } from "k6/metrics";

const baseUrl = (__ENV.BASE_URL || "http://localhost:8000").replace(/\/$/, "");
const token = __ENV.TOKEN;
if (!token) {
  throw new Error("Set TOKEN to a valid log-analyzer-api access token.");
}

const endpoints = [
  { path: "/api/analytics/summary", duration: new Trend("summary_duration", true) },
  { path: "/api/analytics/anomalies", duration: new Trend("anomalies_duration", true) },
  { path: "/api/analytics/services", duration: new Trend("services_duration", true) },
];

export const options = {
  vus: Number(__ENV.VUS || "5"),
  duration: __ENV.DURATION || "60s",
  thresholds: {
    http_req_failed: ["rate<0.01"],
  },
};

export default function () {
  for (const { path, duration } of endpoints) {
    const response = http.get(`${baseUrl}${path}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    duration.add(response.timings.duration);
    check(response, {
      [`${path} responds with 200`]: (result) => result.status === 200,
    });
  }
  sleep(0.5);
}
