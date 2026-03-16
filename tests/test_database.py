from __future__ import annotations

from datetime import date

import pytest

from app.database import (
    get_accuracy,
    get_actual,
    get_forecasts_for_date,
    get_history,
    get_latest_aggregated,
    upsert_actual,
    upsert_aggregated,
    upsert_forecast,
)


# ---- write + basic query ----


@pytest.mark.asyncio
async def test_upsert_and_query_forecast(db):
    await upsert_forecast(
        db, city="shanghai", source="test", model="m1",
        forecast_date=date(2025, 1, 1), target_date=date(2025, 1, 1), max_temp=10.5,
    )
    await db.commit()

    rows = await get_forecasts_for_date(db, city="shanghai", target_date=date(2025, 1, 1))
    assert len(rows) == 1
    assert rows[0]["max_temp"] == 10.5


@pytest.mark.asyncio
async def test_upsert_forecast_dedup(db):
    for temp in (10.0, 12.0):
        await upsert_forecast(
            db, city="shanghai", source="s", model="m",
            forecast_date=date(2025, 2, 1), target_date=date(2025, 2, 1), max_temp=temp,
        )
    await db.commit()

    rows = await get_forecasts_for_date(db, city="shanghai", target_date=date(2025, 2, 1))
    assert len(rows) == 1
    assert rows[0]["max_temp"] == 12.0


@pytest.mark.asyncio
async def test_upsert_actual(db):
    await upsert_actual(db, city="shanghai", obs_date=date(2025, 1, 1), actual_max_temp=11.0)
    await db.commit()

    cursor = await db.execute("SELECT actual_max_temp FROM actuals WHERE city='shanghai'")
    row = await cursor.fetchone()
    assert row["actual_max_temp"] == 11.0


@pytest.mark.asyncio
async def test_upsert_actual_dedup(db):
    await upsert_actual(db, city="shanghai", obs_date=date(2025, 3, 1), actual_max_temp=15.0)
    await upsert_actual(db, city="shanghai", obs_date=date(2025, 3, 1), actual_max_temp=16.0)
    await db.commit()

    row = await get_actual(db, city="shanghai", obs_date=date(2025, 3, 1))
    assert row is not None
    assert row["actual_max_temp"] == 16.0


@pytest.mark.asyncio
async def test_upsert_aggregated(db):
    await upsert_aggregated(
        db, city="shanghai", target_date=date(2025, 1, 1),
        predicted_max_temp=10.0, method="median",
    )
    await db.commit()

    cursor = await db.execute("SELECT predicted_max_temp FROM aggregated WHERE city='shanghai'")
    row = await cursor.fetchone()
    assert row["predicted_max_temp"] == 10.0


# ---- read helpers ----


@pytest.mark.asyncio
async def test_get_forecasts_for_date_multiple_sources(db):
    sources = [("open-meteo", "gfs", 12.0), ("open-meteo", "ecmwf", 13.5), ("owm", "owm", 11.0)]
    for source, model, temp in sources:
        await upsert_forecast(
            db, city="shanghai", source=source, model=model,
            forecast_date=date(2025, 4, 1), target_date=date(2025, 4, 1), max_temp=temp,
        )
    await db.commit()

    rows = await get_forecasts_for_date(db, city="shanghai", target_date=date(2025, 4, 1))
    assert len(rows) == 3
    temps = [r["max_temp"] for r in rows]
    assert sorted(temps) == [11.0, 12.0, 13.5]


@pytest.mark.asyncio
async def test_get_forecasts_for_date_empty(db):
    rows = await get_forecasts_for_date(db, city="shanghai", target_date=date(2099, 1, 1))
    assert rows == []


@pytest.mark.asyncio
async def test_get_latest_aggregated(db):
    await upsert_aggregated(
        db, city="shanghai", target_date=date(2025, 5, 1),
        predicted_max_temp=20.0, method="median",
    )
    await db.commit()

    result = await get_latest_aggregated(db, city="shanghai", target_date=date(2025, 5, 1))
    assert result is not None
    assert result["predicted_max_temp"] == 20.0
    assert result["method"] == "median"


@pytest.mark.asyncio
async def test_get_latest_aggregated_none(db):
    result = await get_latest_aggregated(db, city="shanghai", target_date=date(2099, 1, 1))
    assert result is None


@pytest.mark.asyncio
async def test_get_actual(db):
    await upsert_actual(db, city="shanghai", obs_date=date(2025, 6, 1), actual_max_temp=30.0)
    await db.commit()

    result = await get_actual(db, city="shanghai", obs_date=date(2025, 6, 1))
    assert result is not None
    assert result["actual_max_temp"] == 30.0


@pytest.mark.asyncio
async def test_get_actual_none(db):
    result = await get_actual(db, city="shanghai", obs_date=date(2099, 1, 1))
    assert result is None


@pytest.mark.asyncio
async def test_get_history(db):
    for day_offset in range(5):
        d = date(2025, 7, 1 + day_offset)
        await upsert_aggregated(
            db, city="shanghai", target_date=d,
            predicted_max_temp=25.0 + day_offset, method="median",
        )
        await upsert_actual(db, city="shanghai", obs_date=d, actual_max_temp=24.0 + day_offset)
    await db.commit()

    history = await get_history(db, city="shanghai", days=3)
    assert len(history) == 3
    for point in history:
        assert point["predicted"] is not None
        assert point["actual"] is not None


@pytest.mark.asyncio
async def test_get_history_partial_actuals(db):
    """History should still return predicted values even when actuals are missing."""
    await upsert_aggregated(
        db, city="shanghai", target_date=date(2025, 8, 1),
        predicted_max_temp=28.0, method="median",
    )
    await db.commit()

    history = await get_history(db, city="shanghai", days=10)
    assert len(history) == 1
    assert history[0]["predicted"] == 28.0
    assert history[0]["actual"] is None


@pytest.mark.asyncio
async def test_get_accuracy(db):
    dates = [date(2025, 9, d) for d in range(1, 4)]
    for d in dates:
        await upsert_forecast(
            db, city="shanghai", source="open-meteo", model="gfs",
            forecast_date=d, target_date=d, max_temp=20.0,
        )
        await upsert_forecast(
            db, city="shanghai", source="owm", model="owm",
            forecast_date=d, target_date=d, max_temp=25.0,
        )
        await upsert_actual(db, city="shanghai", obs_date=d, actual_max_temp=21.0)
    await db.commit()

    records = await get_accuracy(db, city="shanghai")
    assert len(records) == 2
    # open-meteo/gfs: |20-21|=1 each day → MAE=1.0
    # owm/owm: |25-21|=4 each day → MAE=4.0
    assert records[0]["source"] == "open-meteo"
    assert records[0]["mae"] == pytest.approx(1.0)
    assert records[0]["sample_count"] == 3
    assert records[1]["source"] == "owm"
    assert records[1]["mae"] == pytest.approx(4.0)


@pytest.mark.asyncio
async def test_get_accuracy_empty(db):
    records = await get_accuracy(db, city="shanghai")
    assert records == []


@pytest.mark.asyncio
async def test_city_isolation(db):
    """Data for different cities should not leak across queries."""
    await upsert_forecast(
        db, city="shanghai", source="s", model="m",
        forecast_date=date(2025, 10, 1), target_date=date(2025, 10, 1), max_temp=20.0,
    )
    await upsert_forecast(
        db, city="beijing", source="s", model="m",
        forecast_date=date(2025, 10, 1), target_date=date(2025, 10, 1), max_temp=18.0,
    )
    await db.commit()

    sh = await get_forecasts_for_date(db, city="shanghai", target_date=date(2025, 10, 1))
    bj = await get_forecasts_for_date(db, city="beijing", target_date=date(2025, 10, 1))
    assert len(sh) == 1 and sh[0]["max_temp"] == 20.0
    assert len(bj) == 1 and bj[0]["max_temp"] == 18.0


# ---- get_source_error_stats ----


@pytest.mark.asyncio
async def test_get_source_error_stats(db):
    """Per-source MAE and mean_bias over a lookback window."""
    from app.database import get_source_error_stats

    before = date(2025, 11, 10)
    for offset in range(1, 6):
        d = date(2025, 11, 10 - offset)
        await upsert_forecast(
            db, city="shanghai", source="open_meteo", model="gfs",
            forecast_date=d, target_date=d, max_temp=20.0,
        )
        await upsert_forecast(
            db, city="shanghai", source="owm", model="owm",
            forecast_date=d, target_date=d, max_temp=25.0,
        )
        await upsert_actual(db, city="shanghai", obs_date=d, actual_max_temp=21.0)
    await db.commit()

    stats = await get_source_error_stats(db, city="shanghai", before_date=before, lookback_days=30)
    assert len(stats) == 2

    by_source = {s["source"]: s for s in stats}
    assert by_source["open_meteo"]["mae"] == pytest.approx(1.0)
    assert by_source["open_meteo"]["mean_bias"] == pytest.approx(-1.0)
    assert by_source["open_meteo"]["sample_count"] == 5
    assert by_source["owm"]["mae"] == pytest.approx(4.0)
    assert by_source["owm"]["mean_bias"] == pytest.approx(4.0)


@pytest.mark.asyncio
async def test_get_source_error_stats_empty(db):
    from app.database import get_source_error_stats

    stats = await get_source_error_stats(db, city="shanghai", before_date=date(2025, 1, 1))
    assert stats == []


@pytest.mark.asyncio
async def test_get_source_error_stats_respects_cutoff(db):
    """Only data within the lookback window should be included."""
    from datetime import timedelta

    from app.database import get_source_error_stats

    before = date(2025, 12, 15)
    for offset in range(1, 4):
        d = before - timedelta(days=offset)
        await upsert_forecast(
            db, city="shanghai", source="s", model="m",
            forecast_date=d, target_date=d, max_temp=20.0,
        )
        await upsert_actual(db, city="shanghai", obs_date=d, actual_max_temp=22.0)
    old_d = before - timedelta(days=40)
    await upsert_forecast(
        db, city="shanghai", source="s", model="m",
        forecast_date=old_d, target_date=old_d, max_temp=50.0,
    )
    await upsert_actual(db, city="shanghai", obs_date=old_d, actual_max_temp=10.0)
    await db.commit()

    stats = await get_source_error_stats(db, city="shanghai", before_date=before, lookback_days=30)
    assert len(stats) == 1
    assert stats[0]["sample_count"] == 3
    assert stats[0]["mae"] == pytest.approx(2.0)


# ---- upsert_aggregated dedup ----


@pytest.mark.asyncio
async def test_upsert_aggregated_dedup(db):
    """Second upsert for same (city, target_date, method) should update the value."""
    await upsert_aggregated(
        db, city="shanghai", target_date=date(2025, 11, 1),
        predicted_max_temp=20.0, method="median",
    )
    await upsert_aggregated(
        db, city="shanghai", target_date=date(2025, 11, 1),
        predicted_max_temp=22.0, method="median",
    )
    await db.commit()

    row = await get_latest_aggregated(db, city="shanghai", target_date=date(2025, 11, 1))
    assert row is not None
    assert row["predicted_max_temp"] == 22.0


# ---- history ordering ----


@pytest.mark.asyncio
async def test_get_history_returns_recent_first(db):
    """History should be ordered by target_date DESC."""
    for day in range(1, 6):
        d = date(2025, 12, day)
        await upsert_aggregated(
            db, city="shanghai", target_date=d,
            predicted_max_temp=20.0 + day, method="median",
        )
    await db.commit()

    history = await get_history(db, city="shanghai", days=5)
    dates = [h["target_date"] for h in history]
    assert dates == sorted(dates, reverse=True)
