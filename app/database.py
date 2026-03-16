from __future__ import annotations

import os
from datetime import UTC, date, datetime, timedelta

import aiosqlite

from app.config import settings

_CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS forecasts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    city        TEXT    NOT NULL,
    source      TEXT    NOT NULL,
    model       TEXT    NOT NULL,
    forecast_date TEXT  NOT NULL,
    target_date TEXT    NOT NULL,
    max_temp    REAL    NOT NULL,
    collected_at TEXT   NOT NULL,
    UNIQUE(city, source, model, forecast_date, target_date)
);

CREATE TABLE IF NOT EXISTS actuals (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    city            TEXT    NOT NULL,
    date            TEXT    NOT NULL,
    actual_max_temp REAL    NOT NULL,
    collected_at    TEXT    NOT NULL,
    UNIQUE(city, date)
);

CREATE TABLE IF NOT EXISTS aggregated (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    city              TEXT    NOT NULL,
    target_date       TEXT    NOT NULL,
    predicted_max_temp REAL   NOT NULL,
    method            TEXT    NOT NULL,
    created_at        TEXT    NOT NULL,
    UNIQUE(city, target_date, method)
);

CREATE TABLE IF NOT EXISTS historical_daily (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    city     TEXT NOT NULL,
    date     TEXT NOT NULL,
    max_temp REAL NOT NULL,
    UNIQUE(city, date)
);
"""

_conn: aiosqlite.Connection | None = None


async def get_db() -> aiosqlite.Connection:
    """Return the shared database connection, creating it on first call."""
    global _conn
    if _conn is None:
        os.makedirs(os.path.dirname(settings.db_path) or ".", exist_ok=True)
        _conn = await aiosqlite.connect(settings.db_path)
        _conn.row_factory = aiosqlite.Row
    return _conn


async def init_db() -> None:
    """Initialise the shared connection and create tables."""
    db = await get_db()
    await db.executescript(_CREATE_TABLES)
    await db.commit()


async def close_db() -> None:
    """Close the shared connection (call on shutdown)."""
    global _conn
    if _conn is not None:
        await _conn.close()
        _conn = None


# ---- write helpers ----


async def upsert_forecast(
    db: aiosqlite.Connection,
    *,
    city: str,
    source: str,
    model: str,
    forecast_date: date,
    target_date: date,
    max_temp: float,
) -> None:
    await db.execute(
        """
        INSERT INTO forecasts (city, source, model, forecast_date, target_date, max_temp, collected_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(city, source, model, forecast_date, target_date)
        DO UPDATE SET max_temp=excluded.max_temp, collected_at=excluded.collected_at
        """,
        (city, source, model, str(forecast_date), str(target_date), max_temp, datetime.now(UTC).isoformat()),
    )


async def upsert_actual(
    db: aiosqlite.Connection,
    *,
    city: str,
    obs_date: date,
    actual_max_temp: float,
) -> None:
    await db.execute(
        """
        INSERT INTO actuals (city, date, actual_max_temp, collected_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(city, date)
        DO UPDATE SET actual_max_temp=excluded.actual_max_temp, collected_at=excluded.collected_at
        """,
        (city, str(obs_date), actual_max_temp, datetime.now(UTC).isoformat()),
    )


async def upsert_aggregated(
    db: aiosqlite.Connection,
    *,
    city: str,
    target_date: date,
    predicted_max_temp: float,
    method: str,
) -> None:
    await db.execute(
        """
        INSERT INTO aggregated (city, target_date, predicted_max_temp, method, created_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(city, target_date, method)
        DO UPDATE SET predicted_max_temp=excluded.predicted_max_temp, created_at=excluded.created_at
        """,
        (city, str(target_date), predicted_max_temp, method, datetime.now(UTC).isoformat()),
    )


# ---- read helpers ----


async def get_forecasts_for_date(
    db: aiosqlite.Connection, *, city: str, target_date: date
) -> list[dict]:
    cursor = await db.execute(
        "SELECT * FROM forecasts WHERE city=? AND target_date=? ORDER BY source, model",
        (city, str(target_date)),
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def get_latest_aggregated(
    db: aiosqlite.Connection, *, city: str, target_date: date
) -> dict | None:
    cursor = await db.execute(
        "SELECT * FROM aggregated WHERE city=? AND target_date=? ORDER BY created_at DESC LIMIT 1",
        (city, str(target_date)),
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


async def get_actual(
    db: aiosqlite.Connection, *, city: str, obs_date: date
) -> dict | None:
    cursor = await db.execute(
        "SELECT * FROM actuals WHERE city=? AND date=?",
        (city, str(obs_date)),
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


async def get_history(
    db: aiosqlite.Connection, *, city: str, days: int = 30
) -> list[dict]:
    cursor = await db.execute(
        """
        SELECT a.target_date, a.predicted_max_temp AS predicted,
               b.actual_max_temp AS actual
        FROM aggregated a
        LEFT JOIN actuals b ON a.city = b.city AND a.target_date = b.date
        WHERE a.city = ?
        ORDER BY a.target_date DESC
        LIMIT ?
        """,
        (city, days),
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def get_source_error_stats(
    db: aiosqlite.Connection, *, city: str, before_date: date, lookback_days: int = 30
) -> list[dict]:
    """Per-source/model MAE and mean bias over a recent window ending before *before_date*."""
    cutoff = str(before_date - timedelta(days=lookback_days))
    cursor = await db.execute(
        """
        SELECT f.source, f.model,
               AVG(ABS(f.max_temp - a.actual_max_temp)) AS mae,
               AVG(f.max_temp - a.actual_max_temp) AS mean_bias,
               COUNT(*) AS sample_count
        FROM forecasts f
        JOIN actuals a ON f.city = a.city AND f.target_date = a.date
        WHERE f.city = ?
          AND a.date >= ?
          AND a.date < ?
        GROUP BY f.source, f.model
        """,
        (city, cutoff, str(before_date)),
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def get_accuracy(
    db: aiosqlite.Connection, *, city: str
) -> list[dict]:
    cursor = await db.execute(
        """
        SELECT f.source, f.model,
               AVG(ABS(f.max_temp - a.actual_max_temp)) AS mae,
               COUNT(*) AS sample_count
        FROM forecasts f
        JOIN actuals a ON f.city = a.city AND f.target_date = a.date
        WHERE f.city = ?
        GROUP BY f.source, f.model
        ORDER BY mae ASC
        """,
        (city,),
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


# ---- historical helpers ----


async def upsert_historical(
    db: aiosqlite.Connection,
    *,
    city: str,
    obs_date: date,
    max_temp: float,
) -> None:
    await db.execute(
        """
        INSERT INTO historical_daily (city, date, max_temp)
        VALUES (?, ?, ?)
        ON CONFLICT(city, date) DO UPDATE SET max_temp=excluded.max_temp
        """,
        (city, str(obs_date), max_temp),
    )


async def get_historical_temps(
    db: aiosqlite.Connection,
    *,
    city: str,
    dates: list[date],
) -> dict[date, float]:
    """Return {date: max_temp} for the requested dates that exist in the cache."""
    if not dates:
        return {}
    placeholders = ",".join("?" for _ in dates)
    cursor = await db.execute(
        f"SELECT date, max_temp FROM historical_daily WHERE city=? AND date IN ({placeholders})",
        [city] + [str(d) for d in dates],
    )
    rows = await cursor.fetchall()
    return {date.fromisoformat(r["date"]): r["max_temp"] for r in rows}
