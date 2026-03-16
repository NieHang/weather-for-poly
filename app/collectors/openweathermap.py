from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.collectors.base import BaseCollector, ForecastResult
from app.config import settings

BASE_URL = "https://api.openweathermap.org/data/2.5/forecast"


class OpenWeatherMapCollector(BaseCollector):
    source_name = "owm"

    async def fetch(self, lat: float, lon: float) -> list[ForecastResult]:
        if not settings.owm_api_key:
            return []

        today = date.today()
        tomorrow = today + timedelta(days=1)

        resp = await self._client.get(
            BASE_URL,
            params={
                "lat": lat,
                "lon": lon,
                "appid": settings.owm_api_key,
                "units": "metric",
            },
        )
        resp.raise_for_status()
        data = resp.json()

        day_max: dict[date, float] = {}
        for item in data.get("list", []):
            dt = datetime.fromtimestamp(item["dt"], tz=timezone.utc).date()
            temp = item["main"]["temp_max"]
            if dt in (today, tomorrow):
                day_max[dt] = max(day_max.get(dt, -999), temp)

        return [
            ForecastResult(source=self.source_name, model="owm", target_date=d, max_temp=t)
            for d, t in sorted(day_max.items())
        ]
