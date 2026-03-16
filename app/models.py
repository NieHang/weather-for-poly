from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel


class ForecastRow(BaseModel):
    id: int | None = None
    city: str
    source: str
    model: str
    forecast_date: date
    target_date: date
    max_temp: float
    collected_at: datetime


class ActualRow(BaseModel):
    id: int | None = None
    city: str
    date: date
    actual_max_temp: float
    collected_at: datetime


class AggregatedRow(BaseModel):
    id: int | None = None
    city: str
    target_date: date
    predicted_max_temp: float
    method: str
    created_at: datetime


# --- API response schemas ---

class ForecastResponse(BaseModel):
    city: str
    target_date: date
    predicted_max_temp: float
    method: str
    updated_at: datetime


class SourceForecast(BaseModel):
    source: str
    model: str
    max_temp: float
    collected_at: datetime


class SourcesResponse(BaseModel):
    city: str
    target_date: date
    forecasts: list[SourceForecast]


class AccuracyRecord(BaseModel):
    source: str
    model: str
    mae: float
    sample_count: int


class AccuracyResponse(BaseModel):
    city: str
    records: list[AccuracyRecord]


class HistoryPoint(BaseModel):
    date: date
    predicted: float | None
    actual: float | None


class HistoryResponse(BaseModel):
    city: str
    points: list[HistoryPoint]


class CityInfo(BaseModel):
    key: str
    lat: float
    lon: float


class CitiesResponse(BaseModel):
    cities: list[CityInfo]


# --- Stability analysis schemas ---

class DayToDayVolatilityResponse(BaseModel):
    mean_abs_change: float
    max_change: float
    pct_above_3c: float
    pct_above_5c: float


class StabilityResponse(BaseModel):
    city: str
    target_month: int
    target_day: int
    mean: float
    std_dev: float
    min_temp: float
    max_temp: float
    percentiles: dict[int, float]
    day_to_day_volatility: DayToDayVolatilityResponse
    deviation_probabilities: dict[str, float]
    stability_rating: str
    sample_count: int
    forecast_temp: float | None = None
