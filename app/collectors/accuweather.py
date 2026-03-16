from __future__ import annotations

import logging
from datetime import date, timedelta

from app.collectors.base import BaseCollector, ForecastResult
from app.config import settings

logger = logging.getLogger(__name__)

GEOPOSITION_URL = "https://dataservice.accuweather.com/locations/v1/cities/geoposition/search"
FORECAST_URL = "https://dataservice.accuweather.com/forecasts/v1/daily/5day"

# Cache location keys to avoid burning free-tier API calls (50/day limit).
_location_key_cache: dict[tuple[float, float], str] = {}


class AccuWeatherCollector(BaseCollector):
    source_name = "accuweather"

    async def _get_location_key(self, lat: float, lon: float) -> str | None:
        cached = _location_key_cache.get((lat, lon))
        if cached:
            return cached

        resp = await self._client.get(
            GEOPOSITION_URL,
            params={"apikey": settings.accuweather_api_key, "q": f"{lat},{lon}"},
        )
        if resp.status_code == 503:
            logger.warning("AccuWeather API quota exceeded (geoposition)")
            return None
        resp.raise_for_status()
        data = resp.json()

        key = data.get("Key")
        if key:
            _location_key_cache[(lat, lon)] = key
        return key

    async def fetch(self, lat: float, lon: float) -> list[ForecastResult]:
        if not settings.accuweather_api_key:
            return []

        location_key = await self._get_location_key(lat, lon)
        if not location_key:
            return []

        resp = await self._client.get(
            f"{FORECAST_URL}/{location_key}",
            params={"apikey": settings.accuweather_api_key, "metric": "true"},
        )
        if resp.status_code == 503:
            logger.warning("AccuWeather API quota exceeded (forecast)")
            return []
        resp.raise_for_status()
        data = resp.json()

        today = date.today()
        tomorrow = today + timedelta(days=1)
        targets = {today, tomorrow}

        results: list[ForecastResult] = []
        for day in data.get("DailyForecasts", []):
            d = date.fromisoformat(day["Date"][:10])
            if d not in targets:
                continue
            max_temp = day["Temperature"]["Maximum"]["Value"]
            results.append(
                ForecastResult(
                    source=self.source_name,
                    model="accuweather",
                    target_date=d,
                    max_temp=max_temp,
                )
            )
        return results
