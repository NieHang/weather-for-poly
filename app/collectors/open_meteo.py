from __future__ import annotations

import logging
from datetime import date, timedelta

logger = logging.getLogger(__name__)

from app.collectors.base import BaseCollector, ForecastResult

MODELS = {
    "gfs": "gfs_seamless",
    "ecmwf": "ecmwf_ifs025",
    "jma": "jma_seamless",
    "gem": "gem_seamless",
    "icon": "icon_seamless",
    "cma": "cma_grapes_global",
    "meteofrance": "meteofrance_seamless",
    "ukmo": "ukmo_seamless",
}

BASE_URL = "https://api.open-meteo.com/v1/forecast"


class OpenMeteoCollector(BaseCollector):
    source_name = "open_meteo"

    async def fetch(self, lat: float, lon: float) -> list[ForecastResult]:
        today = date.today()
        tomorrow = today + timedelta(days=1)
        results: list[ForecastResult] = []

        for label, model_id in MODELS.items():
            try:
                resp = await self._client.get(
                    BASE_URL,
                    params={
                        "latitude": lat,
                        "longitude": lon,
                        "daily": "temperature_2m_max",
                        "timezone": "Asia/Shanghai",
                        "models": model_id,
                        "forecast_days": 2,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                daily = data.get("daily", {})
                dates = daily.get("time", [])
                temps = daily.get("temperature_2m_max", [])
                for d_str, t in zip(dates, temps):
                    d = date.fromisoformat(d_str)
                    if d in (today, tomorrow) and t is not None:
                        results.append(ForecastResult(
                            source=self.source_name,
                            model=label,
                            target_date=d,
                            max_temp=t,
                        ))
            except Exception:
                logger.warning("Open-Meteo model %s failed", label, exc_info=True)
                continue

        return results
