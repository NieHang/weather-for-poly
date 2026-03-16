import type { AccuracyData } from "../types";

interface Props {
  data: AccuracyData | null;
}

const RANK_STYLES: Record<number, string> = {
  0: "bg-amber-100 text-amber-700",
  1: "bg-stone-100 text-stone-500",
  2: "bg-orange-50 text-orange-600",
};

function maeBar(mae: number, maxMae: number): number {
  if (maxMae === 0) return 0;
  return Math.min((mae / maxMae) * 100, 100);
}

export default function AccuracyRanking({ data }: Props) {
  if (!data) {
    return (
      <div className="card">
        <div className="skeleton mb-4 h-4 w-36" />
        <div className="flex flex-col gap-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="skeleton h-10 w-full" />
          ))}
        </div>
      </div>
    );
  }

  if (data.records.length === 0) {
    return (
      <div className="card">
        <h3 className="card-label">准确率排行</h3>
        <p className="mt-6 text-center text-sm text-stone-400">
          积累实际观测数据后将自动生成排行
        </p>
      </div>
    );
  }

  const maxMae = Math.max(...data.records.map((r) => r.mae), 0.1);

  return (
    <div className="card">
      <div className="mb-5 flex items-baseline justify-between">
        <h3 className="card-label">准确率排行</h3>
        <span className="text-xs text-stone-300">MAE 越低越准</span>
      </div>

      <div className="space-y-3">
        {data.records.map((r, i) => {
          const rankStyle = RANK_STYLES[i] ?? "bg-stone-50 text-stone-400";
          return (
            <div key={`${r.source}-${r.model}`} className="group">
              <div className="flex items-center gap-3">
                <span
                  className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${rankStyle}`}
                >
                  {i + 1}
                </span>

                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between">
                    <span className="truncate text-sm font-medium text-stone-700">
                      {r.source}
                      {r.model !== "default" && r.model !== r.source && (
                        <span className="ml-1 text-xs font-normal text-stone-400">
                          / {r.model}
                        </span>
                      )}
                    </span>
                    <span className="ml-2 shrink-0 font-mono text-sm font-medium text-stone-600">
                      {r.mae.toFixed(2)}°C
                    </span>
                  </div>

                  <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-stone-100">
                    <div
                      className="h-full rounded-full bg-indigo-400 transition-all duration-500"
                      style={{
                        width: `${maeBar(r.mae, maxMae)}%`,
                        opacity: 0.6 + 0.4 * (1 - i / Math.max(data.records.length - 1, 1)),
                      }}
                    />
                  </div>

                  <p className="mt-0.5 text-[10px] text-stone-300">
                    {r.sample_count} 个样本
                  </p>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
