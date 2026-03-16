import type { ForecastData } from "../types";

interface Props {
  label: string;
  data: ForecastData | null;
  variant?: "today" | "tomorrow";
}

const METHOD_LABELS: Record<string, string> = {
  median: "中位数",
  weighted_avg: "加权平均",
  bias_corrected: "偏差校正",
  none: "暂无数据",
};

function tempColor(temp: number): string {
  if (temp >= 35) return "text-red-500";
  if (temp >= 28) return "text-orange-500";
  if (temp >= 20) return "text-amber-500";
  if (temp >= 10) return "text-emerald-500";
  return "text-sky-500";
}

function formatTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString("zh-CN", {
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}

export default function ForecastCard({ label, data, variant = "today" }: Props) {
  if (!data) {
    return (
      <div className="card flex flex-col gap-3">
        <div className="skeleton h-4 w-32" />
        <div className="skeleton h-14 w-40" />
        <div className="skeleton h-3 w-48" />
      </div>
    );
  }

  const isNoData = data.method === "none";
  const accentBar =
    variant === "today"
      ? "bg-gradient-to-r from-indigo-500 to-violet-500"
      : "bg-gradient-to-r from-amber-400 to-orange-500";

  return (
    <div className="card group relative overflow-hidden">
      <div className={`absolute left-0 top-0 h-1 w-full ${accentBar}`} />

      <p className="card-label mt-1">{label}</p>

      {isNoData ? (
        <p className="mt-3 text-lg text-stone-400">暂无预报数据</p>
      ) : (
        <>
          <p className={`mt-2 temp-display ${tempColor(data.predicted_max_temp)}`}>
            {data.predicted_max_temp.toFixed(1)}
            <span className="ml-1 text-2xl font-normal text-stone-300">°C</span>
          </p>

          <div className="mt-4 flex flex-wrap items-center gap-2">
            <span className="badge bg-indigo-50 text-indigo-600">
              {METHOD_LABELS[data.method] ?? data.method}
            </span>
            <span className="text-xs text-stone-400">
              {data.target_date}
            </span>
            {data.updated_at && (
              <span className="text-xs text-stone-300">
                更新于 {formatTime(data.updated_at)}
              </span>
            )}
          </div>
        </>
      )}
    </div>
  );
}
