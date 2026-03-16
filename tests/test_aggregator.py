from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.aggregator import (
    MIN_SAMPLES_BIAS,
    MIN_SAMPLES_WEIGHTED,
    _bias_corrected,
    _median,
    _weighted_average,
    aggregate,
)
from app.database import get_latest_aggregated, upsert_actual, upsert_forecast


# ---------------------------------------------------------------------------
# Pure-function unit tests
# ---------------------------------------------------------------------------


def test_median_pure():
    result, method = _median([10.0, 12.0, 14.0, 20.0, 11.0])
    assert method == "median"
    assert result == 12.0


def test_weighted_average_pure():
    forecasts = [
        {"source": "a", "model": "m", "max_temp": 20.0},
        {"source": "b", "model": "m", "max_temp": 30.0},
    ]
    stats_map = {
        ("a", "m"): {"mae": 1.0, "mean_bias": 1.0, "sample_count": 10},
        ("b", "m"): {"mae": 4.0, "mean_bias": 4.0, "sample_count": 10},
    }
    result, method = _weighted_average(forecasts, stats_map)
    assert method == "weighted_avg"
    # a-weight ≈ 1/1.01 ≈ 0.990,  b-weight ≈ 1/4.01 ≈ 0.249
    # result should be much closer to 20 than to 30
    assert 20.0 < result < 23.0


def test_bias_corrected_pure():
    forecasts = [
        {"source": "a", "model": "m", "max_temp": 22.0},
        {"source": "b", "model": "m", "max_temp": 18.0},
    ]
    stats_map = {
        ("a", "m"): {"mae": 2.0, "mean_bias": 2.0, "sample_count": 14},
        ("b", "m"): {"mae": 1.0, "mean_bias": -1.0, "sample_count": 14},
    }
    result, method = _bias_corrected(forecasts, stats_map)
    assert method == "bias_corrected"
    # corrected: a → 22-2=20,  b → 18-(-1)=19
    # b has lower MAE so result should lean toward 19
    assert 19.0 <= result <= 20.0


# ---------------------------------------------------------------------------
# Integration tests (with DB)
# ---------------------------------------------------------------------------


async def _seed_history(
    db,
    *,
    city: str,
    target: date,
    sources: list[tuple[str, str, float, float]],
    days: int,
):
    """Insert *days* of historical forecasts + actuals before *target*.

    Each entry in *sources* is ``(source, model, actual_temp, forecast_temp)``.
    """
    for i in range(1, days + 1):
        d = target - timedelta(days=i)
        actual = sources[0][2]
        await upsert_actual(db, city=city, obs_date=d, actual_max_temp=actual)
        for source, model, _actual, forecast in sources:
            await upsert_forecast(
                db,
                city=city,
                source=source,
                model=model,
                forecast_date=d,
                target_date=d,
                max_temp=forecast,
            )


@pytest.mark.asyncio
async def test_median_aggregation(db):
    """Falls back to simple median when no historical data exists."""
    temps = [10.0, 12.0, 14.0, 20.0, 11.0]
    for i, t in enumerate(temps):
        await upsert_forecast(
            db,
            city="shanghai",
            source=f"s{i}",
            model=f"m{i}",
            forecast_date=date(2025, 3, 1),
            target_date=date(2025, 3, 1),
            max_temp=t,
        )
    await db.commit()

    result = await aggregate(db, city="shanghai", target_date=date(2025, 3, 1))
    assert result == 12.0  # median of [10, 11, 12, 14, 20]

    agg = await get_latest_aggregated(db, city="shanghai", target_date=date(2025, 3, 1))
    assert agg["method"] == "median"


@pytest.mark.asyncio
async def test_aggregate_no_data(db):
    result = await aggregate(db, city="shanghai", target_date=date(2099, 1, 1))
    assert result is None


@pytest.mark.asyncio
async def test_weighted_average_with_history(db):
    """Switches to weighted_avg when >= 7 days of actuals per source exist."""
    target = date(2025, 6, 1)

    # Current-day forecasts
    await upsert_forecast(
        db, city="shanghai", source="s0", model="m0",
        forecast_date=target, target_date=target, max_temp=20.0,
    )
    await upsert_forecast(
        db, city="shanghai", source="s1", model="m1",
        forecast_date=target, target_date=target, max_temp=22.0,
    )
    await upsert_forecast(
        db, city="shanghai", source="s2", model="m2",
        forecast_date=target, target_date=target, max_temp=25.0,
    )

    # 7 days of history:  s0 MAE=1, s1 MAE=3, s2 MAE=5
    await _seed_history(
        db,
        city="shanghai",
        target=target,
        sources=[
            ("s0", "m0", 15.0, 16.0),  # bias +1
            ("s1", "m1", 15.0, 18.0),  # bias +3
            ("s2", "m2", 15.0, 20.0),  # bias +5
        ],
        days=MIN_SAMPLES_WEIGHTED,
    )
    await db.commit()

    result = await aggregate(db, city="shanghai", target_date=target)
    assert result is not None

    agg = await get_latest_aggregated(db, city="shanghai", target_date=target)
    assert agg["method"] == "weighted_avg"

    # s0 (MAE=1) dominates → result pulled toward 20.0, well below median (22.0)
    assert result < 22.0


@pytest.mark.asyncio
async def test_bias_correction_with_history(db):
    """Switches to bias_corrected when >= 14 days of actuals per source exist."""
    target = date(2025, 6, 1)

    # Current-day forecasts (each carries a systematic bias)
    await upsert_forecast(
        db, city="shanghai", source="s0", model="m0",
        forecast_date=target, target_date=target, max_temp=22.0,
    )
    await upsert_forecast(
        db, city="shanghai", source="s1", model="m1",
        forecast_date=target, target_date=target, max_temp=18.0,
    )
    await upsert_forecast(
        db, city="shanghai", source="s2", model="m2",
        forecast_date=target, target_date=target, max_temp=25.0,
    )

    # 14 days of history:  s0 bias=+2, s1 bias=-1, s2 bias=+4
    await _seed_history(
        db,
        city="shanghai",
        target=target,
        sources=[
            ("s0", "m0", 15.0, 17.0),  # bias +2, MAE 2
            ("s1", "m1", 15.0, 14.0),  # bias -1, MAE 1
            ("s2", "m2", 15.0, 19.0),  # bias +4, MAE 4
        ],
        days=MIN_SAMPLES_BIAS,
    )
    await db.commit()

    result = await aggregate(db, city="shanghai", target_date=target)
    assert result is not None

    agg = await get_latest_aggregated(db, city="shanghai", target_date=target)
    assert agg["method"] == "bias_corrected"

    # After bias correction:  s0→20.0, s1→19.0, s2→21.0
    # Raw median (22.0) would be far off; corrected result ≈ 19-21
    assert 19.0 <= result <= 21.0


@pytest.mark.asyncio
async def test_fallback_when_insufficient_history(db):
    """Falls back to median when history is too short for advanced methods."""
    target = date(2025, 6, 1)

    for i in range(5):
        await upsert_forecast(
            db, city="shanghai", source=f"s{i}", model=f"m{i}",
            forecast_date=target, target_date=target, max_temp=18.0 + i * 2,
        )

    # Only 3 days of history – below MIN_SAMPLES_WEIGHTED
    await _seed_history(
        db,
        city="shanghai",
        target=target,
        sources=[(f"s{j}", f"m{j}", 15.0, 16.0 + j) for j in range(5)],
        days=3,
    )
    await db.commit()

    result = await aggregate(db, city="shanghai", target_date=target)
    assert result is not None

    agg = await get_latest_aggregated(db, city="shanghai", target_date=target)
    assert agg["method"] == "median"


@pytest.mark.asyncio
async def test_weighted_not_bias_when_history_between_thresholds(db):
    """Uses weighted_avg (not bias_corrected) when history is 7-13 days."""
    target = date(2025, 6, 1)

    await upsert_forecast(
        db, city="shanghai", source="s0", model="m0",
        forecast_date=target, target_date=target, max_temp=20.0,
    )
    await upsert_forecast(
        db, city="shanghai", source="s1", model="m1",
        forecast_date=target, target_date=target, max_temp=24.0,
    )

    # 10 days – enough for weighted_avg but not bias_corrected
    await _seed_history(
        db,
        city="shanghai",
        target=target,
        sources=[
            ("s0", "m0", 15.0, 16.0),
            ("s1", "m1", 15.0, 18.0),
        ],
        days=10,
    )
    await db.commit()

    result = await aggregate(db, city="shanghai", target_date=target)
    agg = await get_latest_aggregated(db, city="shanghai", target_date=target)
    assert agg["method"] == "weighted_avg"


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


def test_median_single_value():
    result, method = _median([15.0])
    assert method == "median"
    assert result == 15.0


def test_median_two_values():
    result, method = _median([10.0, 20.0])
    assert method == "median"
    assert result == 15.0


def test_weighted_average_equal_mae():
    """When all sources have the same MAE the result equals a simple average."""
    forecasts = [
        {"source": "a", "model": "m", "max_temp": 20.0},
        {"source": "b", "model": "m", "max_temp": 30.0},
    ]
    stats_map = {
        ("a", "m"): {"mae": 2.0, "mean_bias": 0.0, "sample_count": 10},
        ("b", "m"): {"mae": 2.0, "mean_bias": 0.0, "sample_count": 10},
    }
    result, _ = _weighted_average(forecasts, stats_map)
    assert result == pytest.approx(25.0, abs=0.1)


def test_bias_corrected_zero_bias():
    """With zero bias the corrected value equals the original."""
    forecasts = [
        {"source": "a", "model": "m", "max_temp": 20.0},
        {"source": "b", "model": "m", "max_temp": 30.0},
    ]
    stats_map = {
        ("a", "m"): {"mae": 1.0, "mean_bias": 0.0, "sample_count": 14},
        ("b", "m"): {"mae": 1.0, "mean_bias": 0.0, "sample_count": 14},
    }
    result, method = _bias_corrected(forecasts, stats_map)
    assert method == "bias_corrected"
    assert result == pytest.approx(25.0, abs=0.1)


@pytest.mark.asyncio
async def test_aggregate_result_is_rounded(db):
    """Aggregated result should be rounded to 1 decimal place."""
    temps = [10.33, 11.66, 12.99]
    for i, t in enumerate(temps):
        await upsert_forecast(
            db, city="shanghai", source=f"s{i}", model=f"m{i}",
            forecast_date=date(2025, 4, 1), target_date=date(2025, 4, 1), max_temp=t,
        )
    await db.commit()

    result = await aggregate(db, city="shanghai", target_date=date(2025, 4, 1))
    assert result == round(result, 1)


@pytest.mark.asyncio
async def test_aggregate_single_source(db):
    """Aggregation should work even with a single source (median of one)."""
    await upsert_forecast(
        db, city="shanghai", source="only", model="m",
        forecast_date=date(2025, 4, 15), target_date=date(2025, 4, 15), max_temp=18.5,
    )
    await db.commit()

    result = await aggregate(db, city="shanghai", target_date=date(2025, 4, 15))
    assert result == 18.5

    agg = await get_latest_aggregated(db, city="shanghai", target_date=date(2025, 4, 15))
    assert agg["method"] == "median"


@pytest.mark.asyncio
async def test_aggregate_updates_existing_row(db):
    """Re-running aggregate should update the stored prediction."""
    target = date(2025, 5, 1)

    await upsert_forecast(
        db, city="shanghai", source="s0", model="m0",
        forecast_date=target, target_date=target, max_temp=20.0,
    )
    await db.commit()
    first = await aggregate(db, city="shanghai", target_date=target)

    await upsert_forecast(
        db, city="shanghai", source="s0", model="m0",
        forecast_date=target, target_date=target, max_temp=30.0,
    )
    await db.commit()
    second = await aggregate(db, city="shanghai", target_date=target)

    assert first != second
    assert second == 30.0
