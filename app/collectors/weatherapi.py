from __future__ import annotations

from datetime import date

from app.collectors.base import BaseCollector, ForecastResult
from app.config import settings

BASE_URL = "https://api.weatherapi.com/v1/forecast.json"


class WeatherAPICollector(BaseCollector):
    source_name = "weatherapi"

    async def fetch(self, lat: float, lon: float) -> list[ForecastResult]:
        if not settings.weatherapi_key:
            return []

        resp = await self._client.get(
            BASE_URL,
            params={
                "key": settings.weatherapi_key,
                "q": f"{lat},{lon}",
                "days": 2,
            },
        )
        resp.raise_for_status()
        data = resp.json()

        results: list[ForecastResult] = []
        for day in data.get("forecast", {}).get("forecastday", []):
            d = date.fromisoformat(day["date"])
            max_temp = day["day"]["maxtemp_c"]
            results.append(ForecastResult(
                source=self.source_name, model="weatherapi", target_date=d, max_temp=max_temp
            ))
        return results
