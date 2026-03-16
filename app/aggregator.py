from __future__ import annotations

import statistics
from datetime import date

import aiosqlite

from app import database as db_ops

MIN_SAMPLES_WEIGHTED = 7
MIN_SAMPLES_BIAS = 14
_LOOKBACK_DAYS = 30
_EPS = 0.01


def _median(temps: list[float]) -> tuple[float, str]:
    return statistics.median(temps), "median"


def _weighted_average(
    forecasts: list[dict], stats_map: dict[tuple[str, str], dict]
) -> tuple[float, str]:
    """Weighted average using inverse-MAE weights."""
    weighted_sum = 0.0
    total_weight = 0.0
    for f in forecasts:
        st = stats_map[(f["source"], f["model"])]
        w = 1.0 / (st["mae"] + _EPS)
        weighted_sum += f["max_temp"] * w
        total_weight += w
    return weighted_sum / total_weight, "weighted_avg"


def _bias_corrected(
    forecasts: list[dict], stats_map: dict[tuple[str, str], dict]
) -> tuple[float, str]:
    """Correct each source's systematic bias, then weighted-average the corrected values."""
    corrected_temps: list[float] = []
    weights: list[float] = []
    for f in forecasts:
        st = stats_map[(f["source"], f["model"])]
        corrected_temps.append(f["max_temp"] - st["mean_bias"])
        weights.append(1.0 / (st["mae"] + _EPS))
    total_weight = sum(weights)
    result = sum(t * w for t, w in zip(corrected_temps, weights)) / total_weight
    return result, "bias_corrected"


async def aggregate(
    db: aiosqlite.Connection, *, city: str, target_date: date
) -> float | None:
    """Compute aggregated max-temp prediction, auto-selecting the best available method.

    Method selection (progressively upgrades as history accumulates):
      - *median*            – always available, baseline
      - *weighted_avg*      – requires >= 2 sources each with >= 7 days of actuals
      - *bias_corrected*    – requires >= 2 sources each with >= 14 days of actuals
    """
    rows = await db_ops.get_forecasts_for_date(db, city=city, target_date=target_date)
    temps = [r["max_temp"] for r in rows if r.get("max_temp") is not None]
    if not temps:
        return None

    stats = await db_ops.get_source_error_stats(
        db, city=city, before_date=target_date, lookback_days=_LOOKBACK_DAYS
    )
    stats_map: dict[tuple[str, str], dict] = {
        (s["source"], s["model"]): s for s in stats
    }

    usable_bias = [
        r for r in rows
        if (r["source"], r["model"]) in stats_map
        and stats_map[(r["source"], r["model"])]["sample_count"] >= MIN_SAMPLES_BIAS
    ]
    usable_weighted = [
        r for r in rows
        if (r["source"], r["model"]) in stats_map
        and stats_map[(r["source"], r["model"])]["sample_count"] >= MIN_SAMPLES_WEIGHTED
    ]

    if len(usable_bias) >= 2:
        predicted, method = _bias_corrected(usable_bias, stats_map)
    elif len(usable_weighted) >= 2:
        predicted, method = _weighted_average(usable_weighted, stats_map)
    else:
        predicted, method = _median(temps)

    predicted = round(predicted, 1)
    await db_ops.upsert_aggregated(
        db, city=city, target_date=target_date,
        predicted_max_temp=predicted, method=method,
    )
    return predicted
