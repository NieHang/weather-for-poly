export interface ForecastData {
  city: string;
  target_date: string;
  predicted_max_temp: number;
  method: string;
  updated_at: string;
}

export interface SourceForecast {
  source: string;
  model: string;
  max_temp: number;
  collected_at: string;
}

export interface SourcesData {
  city: string;
  target_date: string;
  forecasts: SourceForecast[];
}

export interface AccuracyRecord {
  source: string;
  model: string;
  mae: number;
  sample_count: number;
}

export interface AccuracyData {
  city: string;
  records: AccuracyRecord[];
}

export interface HistoryPoint {
  date: string;
  predicted: number | null;
  actual: number | null;
}

export interface HistoryData {
  city: string;
  points: HistoryPoint[];
}

export interface CityInfo {
  key: string;
  lat: number;
  lon: number;
}
