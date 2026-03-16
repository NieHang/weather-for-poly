from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.aggregator import aggregate
from app.collectors.base import ForecastResult
from app.collectors.accuweather import AccuWeatherCollector
from app.collectors.open_meteo import OpenMeteoCollector
from app.collectors.openweathermap import OpenWeatherMapCollector
from app.collectors.tomorrow_io import TomorrowIOCollector
from app.collectors.visual_crossing import VisualCrossingCollector
from app.collectors.weatherapi import WeatherAPICollector
from app.collectors.wunderground import fetch_actual_max_temp
from app.config import CITIES, settings
from app.database import close_db, get_db, init_db, upsert_actual, upsert_forecast
from app.routers.forecast import router as forecast_router
from app.routers.stability import router as stability_router

logger = logging.getLogger(__name__)

COLLECTORS = [
    OpenMeteoCollector,
    OpenWeatherMapCollector,
    WeatherAPICollector,
    VisualCrossingCollector,
    AccuWeatherCollector,
    TomorrowIOCollector,
]


async def run_actuals_collection() -> None:
    """Fetch yesterday's actual max temp from Wunderground and store it."""
    logger.info("Fetching actual temperatures from Wunderground…")
    db = await get_db()
    yesterday = date.today() - timedelta(days=1)
    try:
        for city_key in CITIES:
            try:
                max_temp = await fetch_actual_max_temp(yesterday)
                if max_temp is not None:
                    await upsert_actual(
                        db, city=city_key, obs_date=yesterday, actual_max_temp=max_temp,
                    )
            except Exception:
                logger.exception(
                    "Wunderground actuals failed for %s on %s", city_key, yesterday,
                )
        await db.commit()
    except Exception:
        logger.exception("Actuals collection encountered an error")
    logger.info("Actuals collection complete.")


async def run_collection() -> None:
    """Fetch forecasts from all sources and persist to DB."""
    logger.info("Starting data collection…")
    db = await get_db()
    try:
        for city_key, coords in CITIES.items():
            for CollectorCls in COLLECTORS:
                collector = CollectorCls()
                try:
                    results: list[ForecastResult] = await collector.fetch(coords.lat, coords.lon)
                    for r in results:
                        await upsert_forecast(
                            db,
                            city=city_key,
                            source=r.source,
                            model=r.model,
                            forecast_date=date.today(),
                            target_date=r.target_date,
                            max_temp=r.max_temp,
                        )
                except Exception:
                    logger.exception("Collector %s failed for %s", CollectorCls.source_name, city_key)
                finally:
                    await collector.close()

            today = date.today()
            tomorrow = today + timedelta(days=1)
            await aggregate(db, city=city_key, target_date=today)
            await aggregate(db, city=city_key, target_date=tomorrow)

        await db.commit()
    except Exception:
        logger.exception("Data collection encountered an error")
    logger.info("Data collection complete.")

    await run_actuals_collection()


def _schedule_jobs(scheduler) -> None:  # type: ignore[no-untyped-def]
    for hour in settings.collect_hours:
        scheduler.add_job(
            run_collection,
            "cron",
            hour=hour,
            minute=0,
            id=f"collect_{hour}",
            replace_existing=True,
        )


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
    await init_db()

    from apscheduler.schedulers.asyncio import AsyncIOScheduler

    scheduler = AsyncIOScheduler()
    _schedule_jobs(scheduler)
    scheduler.start()
    logger.info("Scheduler started – collection hours: %s", settings.collect_hours)

    asyncio.create_task(run_collection())

    yield

    scheduler.shutdown(wait=False)
    await close_db()


app = FastAPI(title="Weather Aggregator", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(forecast_router)
app.include_router(stability_router)

FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
