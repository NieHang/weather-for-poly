from __future__ import annotations

import math
import statistics
from dataclasses import dataclass


@dataclass(frozen=True)
class DayToDayVolatility:
    mean_abs_change: float
    max_change: float
    pct_above_3c: float
    pct_above_5c: float


@dataclass(frozen=True)
class StabilityResult:
    mean: float
    std_dev: float
    min_temp: float
    max_temp: float
    percentiles: dict[int, float]
    day_to_day_volatility: DayToDayVolatility
    deviation_probabilities: dict[str, float]
    stability_rating: str
    sample_count: int


def _compute_percentiles(data: list[float]) -> dict[int, float]:
    """Linear interpolation between closest ranks for the standard percentile set."""
    sorted_data = sorted(data)
    n = len(sorted_data)
    result: dict[int, float] = {}
    for p in (5, 25, 50, 75, 95):
        k = (p / 100) * (n - 1)
        lo = math.floor(k)
        hi = math.ceil(k)
        if lo == hi:
            result[p] = sorted_data[lo]
        else:
            result[p] = sorted_data[lo] * (hi - k) + sorted_data[hi] * (k - lo)
    return {p: round(v, 1) for p, v in result.items()}


def _compute_volatility(
    temps: list[float], days_per_chunk: int
) -> DayToDayVolatility:
    """Day-to-day absolute temperature changes, skipping cross-year boundaries.

    ``temps`` is assumed to be laid out as year-chunks of ``days_per_chunk``
    consecutive days each.  Transitions at chunk boundaries (indices that are
    multiples of ``days_per_chunk``) are excluded so that year-over-year jumps
    don't pollute the volatility statistics.
    """
    changes: list[float] = []
    for i in range(1, len(temps)):
        if days_per_chunk > 0 and i % days_per_chunk == 0:
            continue
        changes.append(abs(temps[i] - temps[i - 1]))

    if not changes:
        return DayToDayVolatility(0.0, 0.0, 0.0, 0.0)

    n = len(changes)
    return DayToDayVolatility(
        mean_abs_change=round(statistics.mean(changes), 2),
        max_change=round(max(changes), 1),
        pct_above_3c=round(sum(1 for c in changes if c > 3) / n * 100, 1),
        pct_above_5c=round(sum(1 for c in changes if c > 5) / n * 100, 1),
    )


def _empirical_cdf(sorted_data: list[float], threshold: float) -> float:
    count = sum(1 for v in sorted_data if v < threshold)
    return count / len(sorted_data)


def _stability_rating(std_dev: float) -> str:
    if std_dev <= 2.0:
        return "low"
    if std_dev <= 4.0:
        return "medium"
    return "high"


def analyze_stability(
    temps: list[float],
    forecast_temp: float,
    *,
    days_per_chunk: int = 7,
    deviation_thresholds: list[float] | None = None,
) -> StabilityResult:
    """Analyse historical temperature distribution relative to a forecast value.

    Parameters
    ----------
    temps:
        Flat list of historical daily max temperatures, laid out as contiguous
        year-chunks of *days_per_chunk* days each (e.g. 40 years × 7 days).
    forecast_temp:
        The forecasted max temperature to evaluate against.
    days_per_chunk:
        Number of consecutive days in each year's window.  Used to skip
        cross-year boundaries when computing day-to-day volatility.
    deviation_thresholds:
        Explicit temperature thresholds for which to compute empirical
        P(actual < threshold).  When *None*, a default set centred on
        *forecast_temp* is generated.
    """
    if not temps:
        raise ValueError("temps must not be empty")

    sorted_temps = sorted(temps)
    mean = statistics.mean(temps)
    std_dev = statistics.pstdev(temps) if len(temps) > 1 else 0.0

    percentiles = _compute_percentiles(temps)
    volatility = _compute_volatility(temps, days_per_chunk)

    if deviation_thresholds is None:
        deviation_thresholds = [
            forecast_temp + offset for offset in (-4, -3, -2, -1, 0, 1, 2)
        ]

    probabilities: dict[str, float] = {}
    for t in deviation_thresholds:
        label = f"<{t:.0f}" if t == int(t) else f"<{t:.1f}"
        probabilities[label] = round(_empirical_cdf(sorted_temps, t) * 100, 1)

    in_range = sum(
        1 for v in temps if forecast_temp - 0.5 <= v <= forecast_temp + 0.5
    )
    probabilities[f"{forecast_temp - 0.5:.1f}~{forecast_temp + 0.5:.1f}"] = round(
        in_range / len(temps) * 100, 1,
    )

    return StabilityResult(
        mean=round(mean, 1),
        std_dev=round(std_dev, 2),
        min_temp=round(min(temps), 1),
        max_temp=round(max(temps), 1),
        percentiles=percentiles,
        day_to_day_volatility=volatility,
        deviation_probabilities=probabilities,
        stability_rating=_stability_rating(std_dev),
        sample_count=len(temps),
    )
