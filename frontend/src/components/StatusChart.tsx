import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { StatusDistribution } from "../types/log";

export function StatusChart({ data }: { data: StatusDistribution[] }) {
  return (
    <section className="panel min-w-0 p-5">
      <div className="mb-5"><h2 className="font-semibold text-slate-100">HTTP status distribution</h2><p className="mt-1 text-xs text-muted">Responses grouped by service</p></div>
      <div className="h-64">
        {data.length ? (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: -18 }}>
              <CartesianGrid stroke="#202b3d" strokeDasharray="3 5" vertical={false} />
              <XAxis dataKey="service_name" tick={{ fill: "#8491a7", fontSize: 10 }} axisLine={false} tickLine={false} interval={0} />
              <YAxis tick={{ fill: "#8491a7", fontSize: 11 }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={{ background: "#111827", border: "1px solid #293549", borderRadius: 10 }} />
              <Legend wrapperStyle={{ color: "#8491a7", fontSize: 11 }} />
              <Bar dataKey="2xx" stackId="status" fill="#48d6b5" radius={[0, 0, 0, 0]} />
              <Bar dataKey="4xx" stackId="status" fill="#fbbf24" />
              <Bar dataKey="5xx" stackId="status" fill="#fb7185" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        ) : <div className="grid h-full place-items-center text-sm text-muted">No status data available.</div>}
      </div>
    </section>
  );
}
