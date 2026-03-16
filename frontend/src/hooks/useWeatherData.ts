import { useEffect, useState } from "react";
import { api } from "../api/client";
import type {
  AccuracyData,
  ForecastData,
  HistoryData,
  SourcesData,
  StabilityData,
} from "../types";

export function useWeatherData(city = "shanghai") {
  const [today, setToday] = useState<ForecastData | null>(null);
  const [tomorrow, setTomorrow] = useState<ForecastData | null>(null);
  const [sources, setSources] = useState<SourcesData | null>(null);
  const [accuracy, setAccuracy] = useState<AccuracyData | null>(null);
  const [history, setHistory] = useState<HistoryData | null>(null);
  const [stability, setStability] = useState<StabilityData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [t, tm, s, a, h] = await Promise.all([
          api.forecastToday(city),
          api.forecastTomorrow(city),
          api.sources(city),
          api.accuracy(city),
          api.history(city),
        ]);
        if (!cancelled) {
          setToday(t);
          setTomorrow(tm);
          setSources(s);
          setAccuracy(a);
          setHistory(h);
        }

        const ft = tm.method !== "none" ? tm.predicted_max_temp : undefined;
        const stab = await api.stability(city, ft).catch(() => null);
        if (!cancelled && stab) setStability(stab);
      } catch (e) {
        if (!cancelled) setError(String(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();
    const interval = setInterval(load, 5 * 60 * 1000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [city]);

  return { today, tomorrow, sources, accuracy, history, stability, loading, error };
}
