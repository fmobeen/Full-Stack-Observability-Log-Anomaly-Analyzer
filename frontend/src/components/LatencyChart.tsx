import { CartesianGrid, Line, LineChart, ReferenceDot, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Anomaly, TimeSeriesPoint } from "../types/log";

interface Props {
  points: TimeSeriesPoint[];
  anomalies: Anomaly[];
}

const clock = (value: string) => new Date(value).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

export function LatencyChart({ points, anomalies }: Props) {
  const data = points.map((point) => ({ ...point, time: clock(point.timestamp) }));
  const anomalyTimes = new Set(anomalies.filter((item) => item.metric === "latency_ms").map((item) => clock(item.timestamp)));
  return (
    <section className="panel min-w-0 p-5">
      <div className="mb-5 flex items-start justify-between">
        <div><h2 className="font-semibold text-slate-100">Latency over time</h2><p className="mt-1 text-xs text-muted">Mean response time · one-minute buckets</p></div>
        <span className="flex items-center gap-2 text-xs text-muted"><span className="h-2 w-2 rounded-full bg-accent" />Latency</span>
      </div>
      <div className="h-64">
        {data.length ? (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 10, right: 12, bottom: 0, left: -16 }}>
              <CartesianGrid stroke="#202b3d" strokeDasharray="3 5" vertical={false} />
              <XAxis dataKey="time" tick={{ fill: "#8491a7", fontSize: 11 }} axisLine={false} tickLine={false} minTickGap={24} />
              <YAxis tick={{ fill: "#8491a7", fontSize: 11 }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={{ background: "#111827", border: "1px solid #293549", borderRadius: 10 }} labelStyle={{ color: "#cbd5e1" }} />
              <Line type="monotone" dataKey="latency_ms" name="Latency (ms)" stroke="#48d6b5" strokeWidth={2} dot={false} activeDot={{ r: 4 }} />
              {data.filter((point) => anomalyTimes.has(point.time)).map((point, index) => (
                <ReferenceDot key={`${point.time}-${index}`} x={point.time} y={point.latency_ms} r={5} fill="#fb7185" stroke="#111827" />
              ))}
            </LineChart>
          </ResponsiveContainer>
        ) : <div className="grid h-full place-items-center text-sm text-muted">No traffic yet. Simulate traffic or upload logs.</div>}
      </div>
    </section>
  );
}
