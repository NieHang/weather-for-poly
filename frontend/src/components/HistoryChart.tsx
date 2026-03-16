import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { HistoryData } from "../types";

interface Props {
  data: HistoryData | null;
}

function formatDate(iso: string): string {
  const parts = iso.split("-");
  if (parts.length === 3) return `${parts[1]}/${parts[2]}`;
  return iso;
}

export default function HistoryChart({ data }: Props) {
  if (!data) {
    return (
      <div className="card">
        <div className="skeleton mb-4 h-4 w-24" />
        <div className="skeleton h-72 w-full" />
      </div>
    );
  }

  if (data.points.length === 0) {
    return (
      <div className="card">
        <h3 className="card-label">历史趋势</h3>
        <p className="mt-10 text-center text-sm text-stone-400">
          暂无历史数据，运行数天后将自动显示
        </p>
      </div>
    );
  }

  const chartData = [...data.points]
    .reverse()
    .map((p) => ({ ...p, label: formatDate(p.date) }));

  return (
    <div className="card">
      <div className="mb-4 flex items-baseline justify-between">
        <h3 className="card-label">历史趋势</h3>
        <span className="text-xs text-stone-300">
          最近 {chartData.length} 天
        </span>
      </div>

      <ResponsiveContainer width="100%" height={300}>
        <AreaChart data={chartData} margin={{ left: 0, right: 8, top: 4, bottom: 4 }}>
          <defs>
            <linearGradient id="gradPredicted" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#6366f1" stopOpacity={0.2} />
              <stop offset="100%" stopColor="#6366f1" stopOpacity={0} />
            </linearGradient>
            <linearGradient id="gradActual" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#f59e0b" stopOpacity={0.2} />
              <stop offset="100%" stopColor="#f59e0b" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e4" />
          <XAxis
            dataKey="label"
            tick={{ fontSize: 11, fill: "#a8a29e" }}
            axisLine={{ stroke: "#e7e5e4" }}
            tickLine={false}
          />
          <YAxis
            unit="°C"
            tick={{ fontSize: 11, fill: "#a8a29e" }}
            axisLine={false}
            tickLine={false}
            width={48}
          />
          <Tooltip
            contentStyle={{
              borderRadius: 12,
              border: "1px solid #e7e5e4",
              boxShadow: "0 4px 12px rgba(0,0,0,0.05)",
              fontFamily: "IBM Plex Mono, monospace",
              fontSize: 13,
            }}
            formatter={(value: string | number) => {
              const n = typeof value === "number" ? value : parseFloat(value);
              return isNaN(n) ? "—" : `${n.toFixed(1)}°C`;
            }}
          />
          <Legend
            iconType="circle"
            wrapperStyle={{ fontSize: 12, color: "#78716c" }}
          />
          <Area
            type="monotone"
            dataKey="predicted"
            name="聚合预测"
            stroke="#6366f1"
            strokeWidth={2}
            fill="url(#gradPredicted)"
            dot={false}
            activeDot={{ r: 4, strokeWidth: 0, fill: "#6366f1" }}
            connectNulls
          />
          <Area
            type="monotone"
            dataKey="actual"
            name="实际观测"
            stroke="#f59e0b"
            strokeWidth={2}
            fill="url(#gradActual)"
            dot={false}
            activeDot={{ r: 4, strokeWidth: 0, fill: "#f59e0b" }}
            connectNulls
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
