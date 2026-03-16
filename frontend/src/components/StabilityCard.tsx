import type { StabilityData } from "../types";

interface Props {
  data: StabilityData | null;
}

const RATING_CONFIG = {
  low: { label: "低波动", color: "text-emerald-700", bg: "bg-emerald-50" },
  medium: { label: "中等波动", color: "text-amber-700", bg: "bg-amber-50" },
  high: { label: "高波动", color: "text-red-700", bg: "bg-red-50" },
} as const;

function BoxPlot({ data }: { data: StabilityData }) {
  const { percentiles, min_temp, max_temp, forecast_temp } = data;
  const p5 = percentiles["5"] ?? min_temp;
  const p25 = percentiles["25"] ?? min_temp;
  const p50 = percentiles["50"] ?? data.mean;
  const p75 = percentiles["75"] ?? max_temp;
  const p95 = percentiles["95"] ?? max_temp;

  const lo = Math.min(min_temp, forecast_temp ?? min_temp);
  const hi = Math.max(max_temp, forecast_temp ?? max_temp);
  const pad = (hi - lo) * 0.05 || 0.5;
  const plotMin = lo - pad;
  const plotMax = hi + pad;
  const range = plotMax - plotMin || 1;
  const pos = (v: number) => ((v - plotMin) / range) * 100;

  return (
    <div className="mb-6 mt-2 px-1">
      {forecast_temp != null && (
        <div className="relative mb-0.5 h-5">
          <span
            className="absolute -translate-x-1/2 whitespace-nowrap text-[10px] font-bold text-orange-600"
            style={{ left: `${pos(forecast_temp)}%` }}
          >
            预报 {forecast_temp.toFixed(1)}°C ▼
          </span>
        </div>
      )}

      <div className="relative h-8">
        <div className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-stone-200" />

        {/* Whisker: P5 – P95 */}
        <div
          className="absolute top-1/2 -translate-y-1/2 border-l border-r border-stone-400"
          style={{
            left: `${pos(p5)}%`,
            width: `${pos(p95) - pos(p5)}%`,
            height: 10,
          }}
        >
          <div className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-stone-400" />
        </div>

        {/* IQR box: P25 – P75 */}
        <div
          className="absolute top-1/2 -translate-y-1/2 rounded border border-indigo-300 bg-indigo-100/80"
          style={{
            left: `${pos(p25)}%`,
            width: `${Math.max(pos(p75) - pos(p25), 0.5)}%`,
            height: 22,
          }}
        />

        {/* Median */}
        <div
          className="absolute top-1/2 -translate-y-1/2 w-0.5 rounded bg-indigo-600"
          style={{ left: `${pos(p50)}%`, height: 26 }}
        />

        {/* Forecast marker */}
        {forecast_temp != null && (
          <div
            className="absolute top-0 h-full w-0.5 bg-orange-500/80"
            style={{ left: `${pos(forecast_temp)}%` }}
          />
        )}
      </div>

      <div className="mt-1.5 flex justify-between text-[10px] text-stone-400">
        <span>{min_temp.toFixed(1)}°C</span>
        <span>{max_temp.toFixed(1)}°C</span>
      </div>

      <div className="mt-1 flex flex-wrap justify-center gap-x-3 text-[10px] text-stone-400">
        <span>P5 {p5.toFixed(1)}°</span>
        <span>P25 {p25.toFixed(1)}°</span>
        <span className="font-medium text-indigo-600">P50 {p50.toFixed(1)}°</span>
        <span>P75 {p75.toFixed(1)}°</span>
        <span>P95 {p95.toFixed(1)}°</span>
      </div>
    </div>
  );
}

export default function StabilityCard({ data }: Props) {
  if (!data) {
    return (
      <div className="card">
        <div className="skeleton mb-4 h-4 w-44" />
        <div className="skeleton mb-3 h-12 w-full" />
        <div className="skeleton mb-3 h-20 w-full" />
        <div className="skeleton h-16 w-full" />
      </div>
    );
  }

  const rating = RATING_CONFIG[data.stability_rating] ?? RATING_CONFIG.medium;
  const probEntries = Object.entries(data.deviation_probabilities);
  const vol = data.day_to_day_volatility;

  return (
    <div className="card">
      {/* Header */}
      <div className="mb-4 flex items-start justify-between">
        <div>
          <h3 className="card-label">历史气温稳定性</h3>
          <p className="mt-0.5 text-[11px] text-stone-300">
            {data.target_month}月{data.target_day}日同期 · {data.sample_count} 个样本
          </p>
        </div>
        <span className={`badge ${rating.bg} ${rating.color}`}>{rating.label}</span>
      </div>

      <BoxPlot data={data} />

      {/* Stats grid */}
      <div className="mb-5 grid grid-cols-4 gap-2">
        {[
          { label: "均值", value: `${data.mean.toFixed(1)}°` },
          { label: "标准差", value: `±${data.std_dev.toFixed(1)}°` },
          { label: "最低", value: `${data.min_temp.toFixed(1)}°` },
          { label: "最高", value: `${data.max_temp.toFixed(1)}°` },
        ].map((s) => (
          <div key={s.label} className="rounded-lg bg-stone-50 px-2 py-2 text-center">
            <p className="text-[10px] text-stone-400">{s.label}</p>
            <p className="font-mono text-sm font-semibold text-stone-700">{s.value}</p>
          </div>
        ))}
      </div>

      {/* Deviation probabilities */}
      {probEntries.length > 0 && (
        <div className="mb-5">
          <h4 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-stone-400">
            偏差概率
          </h4>
          <div className="space-y-2">
            {probEntries.map(([key, prob]) => (
              <div key={key} className="flex items-center gap-2">
                <span className="w-28 shrink-0 truncate text-xs text-stone-500">
                  {key}°C
                </span>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-stone-100">
                  <div
                    className="h-full rounded-full bg-violet-400 transition-all duration-500"
                    style={{ width: `${Math.min(prob, 100)}%` }}
                  />
                </div>
                <span className="w-12 shrink-0 text-right font-mono text-xs font-medium text-stone-600">
                  {prob.toFixed(1)}%
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Day-to-day volatility */}
      <div>
        <h4 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-stone-400">
          逐日波动
        </h4>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {[
            { label: "日均变化", value: `${vol.mean_abs_change.toFixed(1)}°C` },
            { label: "最大变化", value: `${vol.max_change.toFixed(1)}°C` },
            { label: ">3°C 频率", value: `${vol.pct_above_3c.toFixed(1)}%` },
            { label: ">5°C 频率", value: `${vol.pct_above_5c.toFixed(1)}%` },
          ].map((s) => (
            <div key={s.label} className="rounded-lg bg-stone-50 px-2 py-1.5 text-center">
              <p className="text-[10px] text-stone-400">{s.label}</p>
              <p className="font-mono text-xs font-medium text-stone-600">{s.value}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
