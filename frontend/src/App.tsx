import { useCallback, useEffect, useState } from "react";
import { Activity, LoaderCircle, LogOut, RadioTower, RefreshCw, Zap } from "lucide-react";
import { api } from "./api/client";
import { useAuth } from "./auth/AuthProvider";
import { Explorer } from "./components/Explorer";
import { KpiCards } from "./components/KpiCards";
import { LatencyChart } from "./components/LatencyChart";
import { StatusChart } from "./components/StatusChart";
import { UploadDropzone } from "./components/UploadDropzone";
import type { AnalyticsSummary, Anomaly, LogRecord } from "./types/log";

const emptySummary: AnalyticsSummary = {
  total_requests: 0, p95_latency_ms: 0, error_rate: 0, active_anomalies: 0, series: [], status_distribution: []
};

export default function App() {
  const { username, logout } = useAuth();
  const [summary, setSummary] = useState(emptySummary);
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [logs, setLogs] = useState<LogRecord[]>([]);
  const [services, setServices] = useState<string[]>([]);
  const [service, setService] = useState("");
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const [nextSummary, nextAnomalies, nextLogs, nextServices] = await Promise.all([
        api.summary(service || undefined),
        api.anomalies(service || undefined),
        api.logs(service || undefined),
        api.services()
      ]);
      setSummary(nextSummary);
      setAnomalies(nextAnomalies);
      setLogs(nextLogs);
      setServices(nextServices);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load observability data");
    } finally {
      setBusy(false);
    }
  }, [service]);

  useEffect(() => { void refresh(); }, [refresh]);

  const simulate = async () => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api.simulate();
      setNotice(`${result.inserted.toLocaleString()} synthetic log events added`);
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Traffic simulation failed");
      setBusy(false);
    }
  };

  const upload = async (file: File) => {
    setUploading(true);
    setError("");
    setNotice("");
    try {
      const result = await api.upload(file);
      setNotice(`${result.inserted.toLocaleString()} log events uploaded`);
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Log upload failed");
    } finally {
      setUploading(false);
    }
  };

  return (
    <main className="min-h-screen bg-canvas text-slate-100">
      <header className="border-b border-border/80">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-4 px-5 py-4 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 place-items-center rounded-xl bg-accent/10 text-accent"><Activity size={21} /></div>
            <div><p className="font-semibold tracking-tight">SIGNAL<span className="text-accent">/</span>OBSERVE</p><p className="mt-0.5 text-xs text-muted">Full-stack service observability</p></div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <UploadDropzone onUpload={upload} busy={uploading} />
            <button onClick={() => void simulate()} disabled={busy} className="button-primary"><Zap size={15} /> Simulate traffic spike</button>
            <button title="Refresh dashboard" onClick={() => void refresh()} disabled={busy} className="button-secondary"><RefreshCw size={15} className={busy ? "animate-spin" : ""} /></button>
            <span className="px-2 text-xs text-muted">{username}</span>
            <button onClick={logout} className="button-secondary" title="Sign out"><LogOut size={15} /></button>
          </div>
        </div>
      </header>
      <div className="mx-auto max-w-[1440px] space-y-5 px-5 py-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div><div className="flex items-center gap-2 text-xs text-accent"><RadioTower size={14} /> LIVE TELEMETRY</div><h1 className="mt-2 text-2xl font-semibold tracking-tight">Service overview</h1><p className="mt-1 text-sm text-muted">Traffic health, latency signals, and anomalies in one view.</p></div>
          <label className="flex items-center gap-2 text-sm text-muted">
            Service
            <select value={service} onChange={(event) => setService(event.target.value)} className="rounded-lg border border-border bg-panel px-3 py-2 text-slate-200 outline-none focus:border-accent">
              <option value="">All services</option>
              {services.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
          </label>
        </div>
        {(error || notice) && <div role={error ? "alert" : "status"} className={`rounded-lg border px-4 py-3 text-sm ${error ? "border-rose-400/30 bg-rose-400/5 text-rose-300" : "border-accent/30 bg-accent/5 text-accent"}`}>{error || notice}</div>}
        <KpiCards summary={summary} />
        <div className="grid gap-4 xl:grid-cols-2">
          <LatencyChart points={summary.series} anomalies={anomalies} />
          <StatusChart data={summary.status_distribution} />
        </div>
        <Explorer anomalies={anomalies} logs={logs} />
        <footer className="flex items-center justify-between pb-3 text-xs text-muted">
          <span>Signals refresh when data changes</span>
          <span className="inline-flex items-center gap-1.5">{busy ? <LoaderCircle size={13} className="animate-spin" /> : <span className="h-1.5 w-1.5 rounded-full bg-accent" />}{busy ? "Updating" : "Connected"}</span>
        </footer>
      </div>
    </main>
  );
}
