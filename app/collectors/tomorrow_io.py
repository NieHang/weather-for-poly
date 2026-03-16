from __future__ import annotations

import logging
from datetime import date, timedelta

from app.collectors.base import BaseCollector, ForecastResult
from app.config import settings

logger = logging.getLogger(__name__)

FORECAST_URL = "https://api.tomorrow.io/v4/weather/forecast"


class TomorrowIOCollector(BaseCollector):
    source_name = "tomorrow_io"

    async def fetch(self, lat: float, lon: float) -> list[ForecastResult]:
        if not settings.tomorrow_io_api_key:
            return []

        resp = await self._client.get(
            FORECAST_URL,
            params={
                "location": f"{lat},{lon}",
                "timesteps": "1d",
                "apikey": settings.tomorrow_io_api_key,
            },
        )
        if resp.status_code == 429:
            logger.warning("Tomorrow.io API rate limit exceeded")
            return []
        resp.raise_for_status()
        data = resp.json()

        today = date.today()
        tomorrow = today + timedelta(days=1)
        targets = {today, tomorrow}

        results: list[ForecastResult] = []
        for day in data.get("timelines", {}).get("daily", []):
            d = date.fromisoformat(day["time"][:10])
            if d not in targets:
                continue
            max_temp = day["values"]["temperatureMax"]
            results.append(
                ForecastResult(
                    source=self.source_name,
                    model="tomorrow_io",
                    target_date=d,
                    max_temp=max_temp,
                )
            )
        return results
