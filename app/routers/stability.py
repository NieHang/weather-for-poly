from __future__ import annotations

import logging
from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query

from app.collectors.historical import fetch_historical_temps
from app.config import CITIES, DEFAULT_CITY
from app.models import DayToDayVolatilityResponse, StabilityResponse
from app.stability import analyze_stability

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")


@router.get("/stability", response_model=StabilityResponse)
async def stability(
    city: str = Query(DEFAULT_CITY),
    month: int | None = Query(None, ge=1, le=12),
    day: int | None = Query(None, ge=1, le=31),
    target_date: date | None = Query(None),
    forecast_temp: float | None = Query(None),
) -> StabilityResponse:
    if city not in CITIES:
        raise HTTPException(status_code=404, detail=f"Unknown city: {city}")

    if target_date is not None:
        m, d = target_date.month, target_date.day
    elif month is not None and day is not None:
        m, d = month, day
    else:
        tomorrow = date.today() + timedelta(days=1)
        m, d = tomorrow.month, tomorrow.day

    coords = CITIES[city]

    try:
        temps = await fetch_historical_temps(coords.lat, coords.lon, m, d, city=city)
    except Exception:
        logger.exception("Failed to fetch historical data for %s %02d-%02d", city, m, d)
        raise HTTPException(status_code=502, detail="Failed to retrieve historical data")

    if not temps:
        raise HTTPException(status_code=404, detail="No historical data available")

    ft = forecast_temp if forecast_temp is not None else round(sum(temps) / len(temps), 1)
    result = analyze_stability(temps, ft)

    return StabilityResponse(
        city=city,
        target_month=m,
        target_day=d,
        mean=result.mean,
        std_dev=result.std_dev,
        min_temp=result.min_temp,
        max_temp=result.max_temp,
        percentiles=result.percentiles,
        day_to_day_volatility=DayToDayVolatilityResponse(
            mean_abs_change=result.day_to_day_volatility.mean_abs_change,
            max_change=result.day_to_day_volatility.max_change,
            pct_above_3c=result.day_to_day_volatility.pct_above_3c,
            pct_above_5c=result.day_to_day_volatility.pct_above_5c,
        ),
        deviation_probabilities=result.deviation_probabilities,
        stability_rating=result.stability_rating,
        sample_count=result.sample_count,
        forecast_temp=forecast_temp,
    )
