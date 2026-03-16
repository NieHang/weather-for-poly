from __future__ import annotations

from datetime import date, timedelta

from app.collectors.base import BaseCollector, ForecastResult
from app.config import settings

BASE_URL = "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline"


class VisualCrossingCollector(BaseCollector):
    source_name = "visual_crossing"

    async def fetch(self, lat: float, lon: float) -> list[ForecastResult]:
        if not settings.visual_crossing_key:
            return []

        today = date.today()
        tomorrow = today + timedelta(days=1)

        resp = await self._client.get(
            f"{BASE_URL}/{lat},{lon}/{today}/{tomorrow}",
            params={
                "key": settings.visual_crossing_key,
                "unitGroup": "metric",
                "include": "days",
                "contentType": "json",
            },
        )
        resp.raise_for_status()
        data = resp.json()

        results: list[ForecastResult] = []
        for day in data.get("days", []):
            d = date.fromisoformat(day["datetime"])
            results.append(ForecastResult(
                source=self.source_name, model="visual_crossing", target_date=d, max_temp=day["tempmax"]
            ))
        return results
