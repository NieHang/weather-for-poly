from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta

from app.collectors.base import _build_httpx_client
from app.database import get_db, get_historical_temps, upsert_historical

logger = logging.getLogger(__name__)

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

# Open-Meteo Archive API has a generous per-request range but we batch by
# groups of years to keep response sizes reasonable and allow parallelism.
_BATCH_SIZE = 10  # years per request


async def fetch_historical_temps(
    lat: float,
    lon: float,
    month: int,
    day: int,
    *,
    city: str = "shanghai",
    window_days: int = 3,
    years: int = 40,
) -> list[float]:
    """Return historical daily max temps around *month*/*day* over the past *years* years.

    For each year the window spans [target - window_days, target + window_days],
    giving (2 * window_days + 1) days per year.  Results are cached in the
    ``historical_daily`` table so subsequent calls for the same city/dates are
    free.
    """
    target_dates = _build_target_dates(month, day, window_days, years)

    db = await get_db()
    cached = await get_historical_temps(db, city=city, dates=target_dates)

    missing = [d for d in target_dates if d not in cached]
    if missing:
        fetched = await _fetch_from_api(lat, lon, missing)
        for d, temp in fetched.items():
            await upsert_historical(db, city=city, obs_date=d, max_temp=temp)
        await db.commit()
        cached.update(fetched)

    temps = [cached[d] for d in target_dates if d in cached]
    logger.info(
        "Historical data: %d/%d days available for %02d-%02d over %d years",
        len(temps), len(target_dates), month, day, years,
    )
    return temps


def _build_target_dates(
    month: int, day: int, window_days: int, years: int
) -> list[date]:
    """Build list of calendar dates across *years* years, ±window_days around month/day."""
    current_year = date.today().year
    dates: list[date] = []
    for offset in range(1, years + 1):
        year = current_year - offset
        try:
            center = date(year, month, day)
        except ValueError:
            # Feb 29 in non-leap years → use Feb 28
            center = date(year, month, day - 1)
        for delta in range(-window_days, window_days + 1):
            d = center + timedelta(days=delta)
            dates.append(d)
    return sorted(set(dates))


async def _fetch_from_api(
    lat: float, lon: float, dates: list[date]
) -> dict[date, float]:
    """Fetch max temps from Open-Meteo Archive for the given dates.

    Dates are grouped into contiguous ranges, then each range is requested in
    parallel.
    """
    ranges = _contiguous_ranges(sorted(dates))
    results: dict[date, float] = {}
    date_set = set(dates)

    client = _build_httpx_client()
    try:
        sem = asyncio.Semaphore(5)

        async def _fetch_range(start: date, end: date) -> dict[date, float]:
            async with sem:
                resp = await client.get(
                    ARCHIVE_URL,
                    params={
                        "latitude": lat,
                        "longitude": lon,
                        "start_date": str(start),
                        "end_date": str(end),
                        "daily": "temperature_2m_max",
                        "timezone": "Asia/Shanghai",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                daily = data.get("daily", {})
                time_list = daily.get("time", [])
                temp_list = daily.get("temperature_2m_max", [])
                out: dict[date, float] = {}
                for d_str, t in zip(time_list, temp_list):
                    d = date.fromisoformat(d_str)
                    if t is not None and d in date_set:
                        out[d] = t
                return out

        tasks = [_fetch_range(s, e) for s, e in ranges]
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)

        for br in batch_results:
            if isinstance(br, Exception):
                logger.warning("Historical fetch batch failed: %s", br)
                continue
            results.update(br)
    finally:
        await client.aclose()

    logger.info("Fetched %d historical data points in %d requests", len(results), len(ranges))
    return results


def _contiguous_ranges(dates: list[date]) -> list[tuple[date, date]]:
    """Merge sorted dates into contiguous (start, end) ranges.

    Adjacent dates (gap ≤ 1 day) are merged.  Very long ranges are split so no
    single request exceeds ~4000 days (≈11 years) to stay within reasonable API
    response sizes.
    """
    if not dates:
        return []
    max_span = 4000
    ranges: list[tuple[date, date]] = []
    start = end = dates[0]
    for d in dates[1:]:
        if (d - end).days <= 1 and (d - start).days < max_span:
            end = d
        else:
            ranges.append((start, end))
            start = end = d
    ranges.append((start, end))
    return ranges
