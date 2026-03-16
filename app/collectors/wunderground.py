from __future__ import annotations

import logging
from datetime import date

import httpx

from app.collectors.base import _build_httpx_client
from app.config import settings

logger = logging.getLogger(__name__)

STATION_ID = "ZSPD:9:CN"
HISTORY_API = (
    "https://api.weather.com/v1/location/{station}/observations/historical.json"
)


async def fetch_actual_max_temp(obs_date: date) -> float | None:
    """Fetch the observed daily max temperature for ZSPD from Wunderground.

    Uses the Weather Company historical-observations API that powers
    wunderground.com/history.  Returns °C or *None* if unavailable.
    """
    url = HISTORY_API.format(station=STATION_ID)
    date_str = obs_date.strftime("%Y%m%d")

    async with _build_httpx_client() as client:
        resp = await client.get(
            url,
            params={
                "apiKey": settings.wunderground_api_key,
                "units": "m",
                "startDate": date_str,
                "endDate": date_str,
            },
        )
        resp.raise_for_status()
        data = resp.json()

    observations = data.get("observations", [])
    if not observations:
        logger.warning("Wunderground: no observations for ZSPD on %s", obs_date)
        return None

    temps = [o["temp"] for o in observations if o.get("temp") is not None]
    if not temps:
        logger.warning("Wunderground: no valid temps for ZSPD on %s", obs_date)
        return None

    max_temp = float(max(temps))
    logger.info("Wunderground: ZSPD %s actual max = %.1f °C", obs_date, max_temp)
    return max_temp
