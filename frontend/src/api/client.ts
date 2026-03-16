import type {
  AccuracyData,
  CityInfo,
  ForecastData,
  HistoryData,
  SourcesData,
  StabilityData,
} from "../types";

const BASE = "/api";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json() as Promise<T>;
}

export const api = {
  forecastToday: (city = "shanghai") =>
    get<ForecastData>(`/forecast/today?city=${city}`),

  forecastTomorrow: (city = "shanghai") =>
    get<ForecastData>(`/forecast/tomorrow?city=${city}`),

  sources: (city = "shanghai") =>
    get<SourcesData>(`/sources?city=${city}`),

  accuracy: (city = "shanghai") =>
    get<AccuracyData>(`/accuracy?city=${city}`),

  history: (city = "shanghai", days = 30) =>
    get<HistoryData>(`/history?city=${city}&days=${days}`),

  cities: () => get<{ cities: CityInfo[] }>("/cities"),

  stability: (city = "shanghai", forecastTemp?: number) => {
    let path = `/stability?city=${city}`;
    if (forecastTemp != null) path += `&forecast_temp=${forecastTemp}`;
    return get<StabilityData>(path);
  },
};
