from __future__ import annotations

from datetime import date, timedelta

import pytest
from httpx import ASGITransport, AsyncClient

from app.database import (
    close_db,
    get_db,
    init_db,
    upsert_actual,
    upsert_aggregated,
    upsert_forecast,
)


@pytest.fixture(autouse=True)
async def _setup_db():
    await init_db()
    yield
    await close_db()


async def _seed_forecasts(
    city: str = "shanghai", target_date: date | None = None
) -> None:
    target_date = target_date or date.today()
    db = await get_db()
    sources = [
        ("open_meteo", "gfs", 25.0),
        ("open_meteo", "ecmwf", 26.0),
        ("open_meteo", "jma", 24.5),
        ("owm", "owm", 25.5),
        ("weatherapi", "weatherapi", 26.5),
    ]
    for source, model, temp in sources:
        await upsert_forecast(
            db,
            city=city,
            source=source,
            model=model,
            forecast_date=target_date,
            target_date=target_date,
            max_temp=temp,
        )
    await db.commit()


async def _seed_aggregated(
    city: str = "shanghai",
    target_date: date | None = None,
    predicted: float = 25.5,
    method: str = "median",
) -> None:
    target_date = target_date or date.today()
    db = await get_db()
    await upsert_aggregated(
        db,
        city=city,
        target_date=target_date,
        predicted_max_temp=predicted,
        method=method,
    )
    await db.commit()


async def _seed_actual(
    city: str = "shanghai",
    obs_date: date | None = None,
    actual_temp: float = 25.0,
) -> None:
    obs_date = obs_date or date.today()
    db = await get_db()
    await upsert_actual(db, city=city, obs_date=obs_date, actual_max_temp=actual_temp)
    await db.commit()


def _make_client() -> AsyncClient:
    from app.main import app

    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


# ---------------------------------------------------------------------------
# /api/cities
# ---------------------------------------------------------------------------


async def test_cities_endpoint():
    async with _make_client() as ac:
        resp = await ac.get("/api/cities")
    assert resp.status_code == 200
    data = resp.json()
    assert "cities" in data
    assert any(c["key"] == "shanghai" for c in data["cities"])


async def test_cities_contain_coords():
    async with _make_client() as ac:
        resp = await ac.get("/api/cities")
    sh = next(c for c in resp.json()["cities"] if c["key"] == "shanghai")
    assert isinstance(sh["lat"], float)
    assert isinstance(sh["lon"], float)


# ---------------------------------------------------------------------------
# /api/forecast/today
# ---------------------------------------------------------------------------


async def test_forecast_today_empty():
    async with _make_client() as ac:
        resp = await ac.get("/api/forecast/today", params={"city": "shanghai"})
    assert resp.status_code == 200


async def test_forecast_today_fallback_when_no_data():
    async with _make_client() as ac:
        resp = await ac.get("/api/forecast/today")
    data = resp.json()
    assert data["city"] == "shanghai"
    assert data["method"] == "none"
    assert data["predicted_max_temp"] == 0


async def test_forecast_today_with_aggregated_data():
    await _seed_forecasts()
    await _seed_aggregated(predicted=25.5, method="median")

    async with _make_client() as ac:
        resp = await ac.get("/api/forecast/today")
    assert resp.status_code == 200
    data = resp.json()
    assert data["city"] == "shanghai"
    assert data["predicted_max_temp"] == 25.5
    assert data["method"] == "median"
    assert data["target_date"] == str(date.today())


async def test_forecast_today_aggregates_on_demand():
    """When no aggregated row exists but forecasts do, the endpoint triggers aggregation."""
    await _seed_forecasts()

    async with _make_client() as ac:
        resp = await ac.get("/api/forecast/today")
    assert resp.status_code == 200
    data = resp.json()
    assert data["method"] == "median"
    assert data["predicted_max_temp"] == 25.5


# ---------------------------------------------------------------------------
# /api/forecast/tomorrow
# ---------------------------------------------------------------------------


async def test_forecast_tomorrow_empty():
    async with _make_client() as ac:
        resp = await ac.get("/api/forecast/tomorrow")
    assert resp.status_code == 200
    assert resp.json()["method"] == "none"


async def test_forecast_tomorrow_with_data():
    tomorrow = date.today() + timedelta(days=1)
    await _seed_forecasts(target_date=tomorrow)
    await _seed_aggregated(target_date=tomorrow, predicted=27.0)

    async with _make_client() as ac:
        resp = await ac.get("/api/forecast/tomorrow")
    assert resp.status_code == 200
    data = resp.json()
    assert data["predicted_max_temp"] == 27.0
    assert data["target_date"] == str(tomorrow)


# ---------------------------------------------------------------------------
# /api/sources
# ---------------------------------------------------------------------------


async def test_sources_empty():
    async with _make_client() as ac:
        resp = await ac.get("/api/sources")
    assert resp.status_code == 200
    assert resp.json()["forecasts"] == []


async def test_sources_with_data():
    await _seed_forecasts()

    async with _make_client() as ac:
        resp = await ac.get("/api/sources", params={"city": "shanghai"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["city"] == "shanghai"
    assert len(data["forecasts"]) == 5
    for f in data["forecasts"]:
        assert "source" in f
        assert "model" in f
        assert isinstance(f["max_temp"], float)


# ---------------------------------------------------------------------------
# /api/accuracy
# ---------------------------------------------------------------------------


async def test_accuracy_empty():
    async with _make_client() as ac:
        resp = await ac.get("/api/accuracy")
    assert resp.status_code == 200
    assert resp.json()["records"] == []


async def test_accuracy_with_data():
    past = date.today() - timedelta(days=1)
    await _seed_forecasts(target_date=past)
    await _seed_actual(obs_date=past, actual_temp=25.0)

    async with _make_client() as ac:
        resp = await ac.get("/api/accuracy")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["records"]) > 0
    for rec in data["records"]:
        assert "source" in rec and "model" in rec
        assert "mae" in rec and "sample_count" in rec
        assert rec["sample_count"] >= 1


# ---------------------------------------------------------------------------
# /api/history
# ---------------------------------------------------------------------------


async def test_history_empty():
    async with _make_client() as ac:
        resp = await ac.get("/api/history")
    assert resp.status_code == 200
    assert resp.json()["points"] == []


async def test_history_with_data():
    today = date.today()
    await _seed_aggregated(target_date=today, predicted=25.5)
    await _seed_actual(obs_date=today, actual_temp=25.0)

    async with _make_client() as ac:
        resp = await ac.get("/api/history", params={"days": 7})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["points"]) >= 1
    point = data["points"][0]
    assert point["predicted"] == 25.5
    assert point["actual"] == 25.0


async def test_history_days_validation():
    async with _make_client() as ac:
        resp = await ac.get("/api/history", params={"days": 0})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Default city parameter
# ---------------------------------------------------------------------------


async def test_all_endpoints_default_to_shanghai():
    async with _make_client() as ac:
        for path in [
            "/api/forecast/today",
            "/api/forecast/tomorrow",
            "/api/sources",
            "/api/accuracy",
            "/api/history",
        ]:
            resp = await ac.get(path)
            assert resp.status_code == 200
            assert resp.json().get("city") == "shanghai", f"{path} did not default to shanghai"


# ---------------------------------------------------------------------------
# Custom city parameter
# ---------------------------------------------------------------------------


async def test_forecast_today_custom_city():
    async with _make_client() as ac:
        resp = await ac.get("/api/forecast/today", params={"city": "beijing"})
    assert resp.status_code == 200
    assert resp.json()["city"] == "beijing"


async def test_sources_custom_city():
    async with _make_client() as ac:
        resp = await ac.get("/api/sources", params={"city": "beijing"})
    assert resp.status_code == 200
    assert resp.json()["city"] == "beijing"


# ---------------------------------------------------------------------------
# /api/history – boundary values
# ---------------------------------------------------------------------------


async def test_history_max_days():
    async with _make_client() as ac:
        resp = await ac.get("/api/history", params={"days": 365})
    assert resp.status_code == 200


async def test_history_over_max_days():
    async with _make_client() as ac:
        resp = await ac.get("/api/history", params={"days": 366})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# /api/sources for tomorrow
# ---------------------------------------------------------------------------


async def test_sources_returns_correct_date():
    await _seed_forecasts()

    async with _make_client() as ac:
        resp = await ac.get("/api/sources")
    data = resp.json()
    assert data["target_date"] == str(date.today())


# ---------------------------------------------------------------------------
# Response schema validation
# ---------------------------------------------------------------------------


async def test_forecast_response_has_all_fields():
    await _seed_forecasts()
    await _seed_aggregated()

    async with _make_client() as ac:
        resp = await ac.get("/api/forecast/today")
    data = resp.json()
    for field in ("city", "target_date", "predicted_max_temp", "method", "updated_at"):
        assert field in data, f"Missing field: {field}"


async def test_accuracy_mae_is_rounded():
    """MAE values should be rounded to 2 decimal places."""
    past = date.today() - timedelta(days=1)
    db = await get_db()
    await upsert_forecast(
        db, city="shanghai", source="s", model="m",
        forecast_date=past, target_date=past, max_temp=20.333,
    )
    await upsert_actual(db, city="shanghai", obs_date=past, actual_max_temp=21.0)
    await db.commit()

    async with _make_client() as ac:
        resp = await ac.get("/api/accuracy")
    data = resp.json()
    assert len(data["records"]) == 1
    mae_str = str(data["records"][0]["mae"])
    decimal_places = len(mae_str.split(".")[-1]) if "." in mae_str else 0
    assert decimal_places <= 2
