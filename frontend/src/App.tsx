import AccuracyRanking from "./components/AccuracyRanking";
import ForecastCard from "./components/ForecastCard";
import HistoryChart from "./components/HistoryChart";
import SourceComparison from "./components/SourceComparison";
import StabilityCard from "./components/StabilityCard";
import { useWeatherData } from "./hooks/useWeatherData";

function LastUpdated({ iso }: { iso: string | undefined }) {
  if (!iso) return null;
  try {
    const d = new Date(iso);
    const str = d.toLocaleString("zh-CN", {
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
    return <>{str}</>;
  } catch {
    return null;
  }
}

export default function App() {
  const { today, tomorrow, sources, accuracy, history, stability, loading, error } =
    useWeatherData();

  const lastUpdate = today?.updated_at ?? tomorrow?.updated_at;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
      <header className="mb-8 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-stone-900 sm:text-3xl">
            上海最高气温
            <span className="ml-2 bg-gradient-to-r from-indigo-600 to-violet-500 bg-clip-text text-transparent">
              聚合预测
            </span>
          </h1>
          <p className="mt-1 text-sm text-stone-400">
            多模型集合预报 · 自动聚合 · 持续验证
          </p>
        </div>
        <div className="flex items-center gap-3 text-xs text-stone-400">
          {loading && (
            <span className="flex items-center gap-1.5">
              <span className="inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-indigo-400" />
              刷新中
            </span>
          )}
          {lastUpdate && (
            <span>
              最后更新 <LastUpdated iso={lastUpdate} />
            </span>
          )}
        </div>
      </header>

      {/* Error banner */}
      {error && (
        <div className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">
          数据加载失败：{error}
        </div>
      )}

      {/* Hero forecast cards */}
      <section
        className="grid gap-4 sm:grid-cols-2"
        style={{ animationDelay: "0.1s" }}
      >
        <div className="animate-slide-up" style={{ animationDelay: "0.05s" }}>
          <ForecastCard label="今日最高气温" data={today} variant="today" />
        </div>
        <div className="animate-slide-up" style={{ animationDelay: "0.15s" }}>
          <ForecastCard label="明日最高气温" data={tomorrow} variant="tomorrow" />
        </div>
      </section>

      {/* Charts row */}
      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="animate-slide-up" style={{ animationDelay: "0.25s" }}>
          <SourceComparison data={sources} />
        </div>
        <div className="animate-slide-up" style={{ animationDelay: "0.35s" }}>
          <AccuracyRanking data={accuracy} />
        </div>
      </section>

      {/* Stability analysis */}
      <section className="mt-6 animate-slide-up" style={{ animationDelay: "0.45s" }}>
        <StabilityCard data={stability} />
      </section>

      {/* History chart */}
      <section className="mt-6 animate-slide-up" style={{ animationDelay: "0.55s" }}>
        <HistoryChart data={history} />
      </section>

      {/* Footer */}
      <footer className="mt-10 border-t border-stone-200/60 pt-4 text-center text-xs text-stone-300">
        数据每天 06:00 / 12:00 / 18:00 自动采集 · 聚合自 Open-Meteo、OpenWeatherMap、WeatherAPI、Visual Crossing、AccuWeather、Tomorrow.io
      </footer>
    </div>
  );
}
