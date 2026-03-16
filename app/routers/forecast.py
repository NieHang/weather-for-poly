from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Query

from app import database as db_ops
from app.aggregator import aggregate
from app.config import CITIES, DEFAULT_CITY
from app.models import (
    AccuracyRecord,
    AccuracyResponse,
    CitiesResponse,
    CityInfo,
    ForecastResponse,
    HistoryPoint,
    HistoryResponse,
    SourceForecast,
    SourcesResponse,
)

router = APIRouter(prefix="/api")


@router.get("/forecast/today", response_model=ForecastResponse)
async def forecast_today(city: str = Query(DEFAULT_CITY)):
    db = await db_ops.get_db()
    today = date.today()
    row = await db_ops.get_latest_aggregated(db, city=city, target_date=today)
    if not row:
        await aggregate(db, city=city, target_date=today)
        await db.commit()
        row = await db_ops.get_latest_aggregated(db, city=city, target_date=today)
    if not row:
        return ForecastResponse(
            city=city, target_date=today, predicted_max_temp=0,
            method="none", updated_at=datetime.now(UTC),
        )
    return ForecastResponse(
        city=city, target_date=date.fromisoformat(row["target_date"]),
        predicted_max_temp=row["predicted_max_temp"],
        method=row["method"], updated_at=row["created_at"],
    )


@router.get("/forecast/tomorrow", response_model=ForecastResponse)
async def forecast_tomorrow(city: str = Query(DEFAULT_CITY)):
    db = await db_ops.get_db()
    tomorrow = date.today() + timedelta(days=1)
    row = await db_ops.get_latest_aggregated(db, city=city, target_date=tomorrow)
    if not row:
        await aggregate(db, city=city, target_date=tomorrow)
        await db.commit()
        row = await db_ops.get_latest_aggregated(db, city=city, target_date=tomorrow)
    if not row:
        return ForecastResponse(
            city=city, target_date=tomorrow, predicted_max_temp=0,
            method="none", updated_at=datetime.now(UTC),
        )
    return ForecastResponse(
        city=city, target_date=date.fromisoformat(row["target_date"]),
        predicted_max_temp=row["predicted_max_temp"],
        method=row["method"], updated_at=row["created_at"],
    )


@router.get("/sources", response_model=SourcesResponse)
async def sources(city: str = Query(DEFAULT_CITY)):
    db = await db_ops.get_db()
    today = date.today()
    rows = await db_ops.get_forecasts_for_date(db, city=city, target_date=today)
    return SourcesResponse(
        city=city,
        target_date=today,
        forecasts=[
            SourceForecast(
                source=r["source"], model=r["model"],
                max_temp=r["max_temp"], collected_at=r["collected_at"],
            )
            for r in rows
        ],
    )


@router.get("/accuracy", response_model=AccuracyResponse)
async def accuracy(city: str = Query(DEFAULT_CITY)):
    db = await db_ops.get_db()
    rows = await db_ops.get_accuracy(db, city=city)
    return AccuracyResponse(
        city=city,
        records=[
            AccuracyRecord(
                source=r["source"], model=r["model"],
                mae=round(r["mae"], 2), sample_count=r["sample_count"],
            )
            for r in rows
        ],
    )


@router.get("/history", response_model=HistoryResponse)
async def history(city: str = Query(DEFAULT_CITY), days: int = Query(30, ge=1, le=365)):
    db = await db_ops.get_db()
    rows = await db_ops.get_history(db, city=city, days=days)
    return HistoryResponse(
        city=city,
        points=[
            HistoryPoint(
                date=r["target_date"],
                predicted=r["predicted"],
                actual=r["actual"],
            )
            for r in rows
        ],
    )


@router.get("/cities", response_model=CitiesResponse)
async def cities():
    return CitiesResponse(
        cities=[
            CityInfo(key=k, lat=c.lat, lon=c.lon)
            for k, c in CITIES.items()
        ]
    )
