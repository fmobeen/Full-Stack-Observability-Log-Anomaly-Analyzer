import { Activity, AlertTriangle, Gauge, Radio } from "lucide-react";
import type { AnalyticsSummary } from "../types/log";

interface Props {
  summary: AnalyticsSummary;
}

const number = new Intl.NumberFormat("en-US");

export function KpiCards({ summary }: Props) {
  const cards = [
    { label: "Total requests", value: number.format(summary.total_requests), icon: Activity, tone: "text-accent" },
    { label: "P95 latency", value: `${summary.p95_latency_ms.toFixed(0)} ms`, icon: Gauge, tone: "text-sky-400" },
    { label: "5xx error rate", value: `${summary.error_rate.toFixed(2)}%`, icon: Radio, tone: "text-orange-400" },
    { label: "Active anomalies", value: number.format(summary.active_anomalies), icon: AlertTriangle, tone: "text-rose-400" }
  ];

  return (
    <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map(({ label, value, icon: Icon, tone }) => (
        <article className="panel flex items-center justify-between p-5" key={label}>
          <div>
            <p className="text-sm text-muted">{label}</p>
            <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-100">{value}</p>
          </div>
          <div className={`rounded-xl bg-white/[0.04] p-3 ${tone}`}><Icon size={20} /></div>
        </article>
      ))}
    </section>
  );
}
