import { useState } from "react";
import type { Anomaly, LogRecord } from "../types/log";

interface Props {
  anomalies: Anomaly[];
  logs: LogRecord[];
}

type Tab = "anomalies" | "logs";

export function Explorer({ anomalies, logs }: Props) {
  const [tab, setTab] = useState<Tab>("anomalies");
  return (
    <section className="panel overflow-hidden">
      <div className="flex items-center justify-between border-b border-border px-5 py-4">
        <div><h2 className="font-semibold text-slate-100">Event explorer</h2><p className="mt-1 text-xs text-muted">Investigate anomalies and recent requests</p></div>
        <div className="flex rounded-lg bg-canvas p-1 text-xs">
          {(["anomalies", "logs"] as const).map((value) => (
            <button key={value} onClick={() => setTab(value)} className={`rounded-md px-3 py-1.5 capitalize ${tab === value ? "bg-panel text-slate-100" : "text-muted"}`}>
              {value} <span className="ml-1 text-muted">{value === "anomalies" ? anomalies.length : logs.length}</span>
            </button>
          ))}
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="bg-white/[0.02] text-[11px] uppercase tracking-wider text-muted">
            {tab === "anomalies" ? (
              <tr>{["Detected", "Service", "Signal", "Severity", "Z-score", "Trace IDs"].map((item) => <th className="px-5 py-3 font-medium" key={item}>{item}</th>)}</tr>
            ) : (
              <tr>{["Timestamp", "Trace ID", "Service", "Status", "Latency", "Endpoint"].map((item) => <th className="px-5 py-3 font-medium" key={item}>{item}</th>)}</tr>
            )}
          </thead>
          {tab === "anomalies" ? (
            <tbody className="divide-y divide-border/70">
              {anomalies.map((item, index) => (
                <tr key={`${item.timestamp}-${item.service_name}-${item.metric}-${index}`} className="hover:bg-white/[0.02]">
                  <td className="whitespace-nowrap px-5 py-3 text-slate-300">{new Date(item.timestamp).toLocaleString()}</td>
                  <td className="px-5 py-3 text-slate-200">{item.service_name}</td>
                  <td className="px-5 py-3 text-slate-300">{item.summary}</td>
                  <td className="px-5 py-3"><span className={`badge ${item.severity === "CRITICAL" ? "bg-rose-400/10 text-rose-300" : "bg-amber-400/10 text-amber-300"}`}>{item.severity}</span></td>
                  <td className="px-5 py-3 font-mono text-slate-300">{item.z_score.toFixed(2)}σ</td>
                  <td className="px-5 py-3 font-mono text-xs text-muted">{item.trace_ids.slice(0, 2).join(", ") || "—"}</td>
                </tr>
              ))}
              {!anomalies.length && <tr><td colSpan={6} className="px-5 py-10 text-center text-muted">No anomalies detected in this time range.</td></tr>}
            </tbody>
          ) : (
            <tbody className="divide-y divide-border/70">
              {logs.map((item, index) => (
                <tr key={`${item.trace_id}-${index}`} className="hover:bg-white/[0.02]">
                  <td className="whitespace-nowrap px-5 py-3 text-slate-300">{new Date(item.timestamp).toLocaleString()}</td>
                  <td className="px-5 py-3 font-mono text-xs text-slate-300">{item.trace_id}</td>
                  <td className="px-5 py-3 text-slate-200">{item.service_name}</td>
                  <td className={`px-5 py-3 font-mono ${item.status_code >= 500 ? "text-rose-300" : "text-slate-300"}`}>{item.status_code}</td>
                  <td className="px-5 py-3 text-slate-300">{item.latency_ms.toFixed(1)} ms</td>
                  <td className="px-5 py-3 font-mono text-xs text-muted">{item.endpoint}</td>
                </tr>
              ))}
              {!logs.length && <tr><td colSpan={6} className="px-5 py-10 text-center text-muted">No logs found. Upload a log file or simulate traffic.</td></tr>}
            </tbody>
          )}
        </table>
      </div>
    </section>
  );
}
