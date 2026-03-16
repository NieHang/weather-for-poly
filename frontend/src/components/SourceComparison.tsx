import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { SourcesData } from "../types";

interface Props {
  data: SourcesData | null;
}

const PALETTE = [
  "#6366f1", "#8b5cf6", "#a78bfa",
  "#f59e0b", "#f97316", "#ef4444",
  "#10b981", "#06b6d4", "#3b82f6",
  "#ec4899", "#14b8a6", "#84cc16",
];

function shortName(source: string, model: string): string {
  const s = source.replace(/[-_]/g, " ");
  if (source === model || model === "default") return s;
  const m = model.length > 12 ? model.slice(0, 12) + "…" : model;
  return `${s} / ${m}`;
}

export default function SourceComparison({ data }: Props) {
  if (!data) {
    return (
      <div className="card">
        <div className="skeleton mb-4 h-4 w-28" />
        <div className="skeleton h-64 w-full" />
      </div>
    );
  }

  if (data.forecasts.length === 0) {
    return (
      <div className="card">
        <h3 className="card-label">各源预报对比</h3>
        <p className="mt-6 text-center text-sm text-stone-400">暂无数据源预报</p>
      </div>
    );
  }

  const sorted = [...data.forecasts].sort((a, b) => b.max_temp - a.max_temp);
  const chartData = sorted.map((f) => ({
    name: shortName(f.source, f.model),
    temp: f.max_temp,
  }));

  const temps = chartData.map((d) => d.temp);
  const minT = Math.floor(Math.min(...temps)) - 1;
  const maxT = Math.ceil(Math.max(...temps)) + 1;

  return (
    <div className="card">
      <div className="mb-4 flex items-baseline justify-between">
        <h3 className="card-label">各源预报对比</h3>
        <span className="text-xs text-stone-300">{data.target_date}</span>
      </div>

      <ResponsiveContainer width="100%" height={Math.max(260, chartData.length * 36 + 40)}>
        <BarChart data={chartData} layout="vertical" margin={{ left: 8, right: 40, top: 4, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e4" horizontal={false} />
          <XAxis
            type="number"
            domain={[minT, maxT]}
            unit="°C"
            tick={{ fontSize: 11, fill: "#a8a29e" }}
            axisLine={{ stroke: "#e7e5e4" }}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="name"
            width={120}
            tick={{ fontSize: 11, fill: "#78716c" }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            contentStyle={{
              borderRadius: 12,
              border: "1px solid #e7e5e4",
              boxShadow: "0 4px 12px rgba(0,0,0,0.05)",
              fontFamily: "IBM Plex Mono, monospace",
              fontSize: 13,
            }}
            formatter={(value: number) => [`${value.toFixed(1)}°C`, "预报"]}
          />
          <Bar dataKey="temp" radius={[0, 6, 6, 0]} barSize={20}>
            {chartData.map((_, i) => (
              <Cell key={i} fill={PALETTE[i % PALETTE.length]} fillOpacity={0.85} />
            ))}
            <LabelList
              dataKey="temp"
              position="right"
              style={{ fontSize: 11, fill: "#78716c", fontFamily: "IBM Plex Mono, monospace" }}
              formatter={(v: number) => `${v.toFixed(1)}°`}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
