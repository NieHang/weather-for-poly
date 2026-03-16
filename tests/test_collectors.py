from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch

import httpx
import pytest
import respx

from app.collectors.open_meteo import OpenMeteoCollector
from app.collectors.openweathermap import OpenWeatherMapCollector
from app.collectors.visual_crossing import VisualCrossingCollector
from app.collectors.weatherapi import WeatherAPICollector

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
TODAY_STR = str(TODAY)
TOMORROW_STR = str(TOMORROW)

LAT, LON = 31.23, 121.47

# ---------------------------------------------------------------------------
# Open-Meteo
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@respx.mock
async def test_open_meteo_collector():
    respx.get("https://api.open-meteo.com/v1/forecast").mock(
        return_value=httpx.Response(200, json={
            "daily": {
                "time": [TODAY_STR, TOMORROW_STR],
                "temperature_2m_max": [22.5, 24.0],
            }
        })
    )

    collector = OpenMeteoCollector()
    results = await collector.fetch(LAT, LON)
    await collector.close()

    assert len(results) >= 2
    assert all(r.source == "open_meteo" for r in results)


@pytest.mark.asyncio
@respx.mock
async def test_open_meteo_handles_error():
    respx.get("https://api.open-meteo.com/v1/forecast").mock(
        return_value=httpx.Response(500)
    )

    collector = OpenMeteoCollector()
    results = await collector.fetch(LAT, LON)
    await collector.close()

    assert results == []


@pytest.mark.asyncio
@respx.mock
async def test_open_meteo_skips_null_temps():
    """Null temperature values in the API response should be ignored."""
    respx.get("https://api.open-meteo.com/v1/forecast").mock(
        return_value=httpx.Response(200, json={
            "daily": {
                "time": [TODAY_STR, TOMORROW_STR],
                "temperature_2m_max": [None, 24.0],
            }
        })
    )

    collector = OpenMeteoCollector()
    results = await collector.fetch(LAT, LON)
    await collector.close()

    for r in results:
        assert r.max_temp is not None
    tomorrow_results = [r for r in results if r.target_date == TOMORROW]
    assert all(r.max_temp == 24.0 for r in tomorrow_results)


@pytest.mark.asyncio
@respx.mock
async def test_open_meteo_empty_daily_response():
    """Empty daily data should return an empty list."""
    respx.get("https://api.open-meteo.com/v1/forecast").mock(
        return_value=httpx.Response(200, json={
            "daily": {"time": [], "temperature_2m_max": []}
        })
    )

    collector = OpenMeteoCollector()
    results = await collector.fetch(LAT, LON)
    await collector.close()

    assert results == []


@pytest.mark.asyncio
@respx.mock
async def test_open_meteo_partial_model_failure():
    """If one model endpoint fails, the rest should still return results."""
    call_count = 0

    def side_effect(request):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return httpx.Response(500)
        return httpx.Response(200, json={
            "daily": {
                "time": [TODAY_STR, TOMORROW_STR],
                "temperature_2m_max": [22.0, 23.0],
            }
        })

    respx.get("https://api.open-meteo.com/v1/forecast").mock(side_effect=side_effect)

    collector = OpenMeteoCollector()
    results = await collector.fetch(LAT, LON)
    await collector.close()

    assert len(results) > 0


# ---------------------------------------------------------------------------
# OpenWeatherMap
# ---------------------------------------------------------------------------

def _build_owm_list() -> list[dict]:
    """Build a realistic OWM 3-hour forecast list for today and tomorrow."""
    import calendar

    base_today = calendar.timegm(TODAY.timetuple())
    base_tomorrow = calendar.timegm(TOMORROW.timetuple())
    return [
        {"dt": base_today, "main": {"temp_max": 20.0}},
        {"dt": base_today + 10800, "main": {"temp_max": 23.5}},
        {"dt": base_today + 21600, "main": {"temp_max": 25.0}},
        {"dt": base_tomorrow, "main": {"temp_max": 18.0}},
        {"dt": base_tomorrow + 10800, "main": {"temp_max": 22.0}},
    ]


@pytest.mark.asyncio
@respx.mock
async def test_owm_collector():
    respx.get("https://api.openweathermap.org/data/2.5/forecast").mock(
        return_value=httpx.Response(200, json={"list": _build_owm_list()})
    )

    with patch("app.collectors.openweathermap.settings") as mock_settings:
        mock_settings.owm_api_key = "test-key"
        collector = OpenWeatherMapCollector()
        results = await collector.fetch(LAT, LON)
        await collector.close()

    assert len(results) == 2
    assert all(r.source == "owm" for r in results)
    today_result = next(r for r in results if r.target_date == TODAY)
    assert today_result.max_temp == 25.0
    tomorrow_result = next(r for r in results if r.target_date == TOMORROW)
    assert tomorrow_result.max_temp == 22.0


@pytest.mark.asyncio
async def test_owm_collector_no_key():
    with patch("app.collectors.openweathermap.settings") as mock_settings:
        mock_settings.owm_api_key = ""
        collector = OpenWeatherMapCollector()
        results = await collector.fetch(LAT, LON)
        await collector.close()

    assert results == []


@pytest.mark.asyncio
@respx.mock
async def test_owm_collector_handles_error():
    respx.get("https://api.openweathermap.org/data/2.5/forecast").mock(
        return_value=httpx.Response(500)
    )

    with patch("app.collectors.openweathermap.settings") as mock_settings:
        mock_settings.owm_api_key = "test-key"
        collector = OpenWeatherMapCollector()
        with pytest.raises(httpx.HTTPStatusError):
            await collector.fetch(LAT, LON)
        await collector.close()


@pytest.mark.asyncio
@respx.mock
async def test_owm_collector_empty_list():
    """An empty forecast list should produce no results."""
    respx.get("https://api.openweathermap.org/data/2.5/forecast").mock(
        return_value=httpx.Response(200, json={"list": []})
    )

    with patch("app.collectors.openweathermap.settings") as mock_settings:
        mock_settings.owm_api_key = "test-key"
        collector = OpenWeatherMapCollector()
        results = await collector.fetch(LAT, LON)
        await collector.close()

    assert results == []


# ---------------------------------------------------------------------------
# WeatherAPI
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@respx.mock
async def test_weatherapi_collector():
    respx.get("https://api.weatherapi.com/v1/forecast.json").mock(
        return_value=httpx.Response(200, json={
            "forecast": {
                "forecastday": [
                    {"date": TODAY_STR, "day": {"maxtemp_c": 26.3}},
                    {"date": TOMORROW_STR, "day": {"maxtemp_c": 28.1}},
                ]
            }
        })
    )

    with patch("app.collectors.weatherapi.settings") as mock_settings:
        mock_settings.weatherapi_key = "test-key"
        collector = WeatherAPICollector()
        results = await collector.fetch(LAT, LON)
        await collector.close()

    assert len(results) == 2
    assert all(r.source == "weatherapi" for r in results)
    assert results[0].max_temp == 26.3
    assert results[1].max_temp == 28.1


@pytest.mark.asyncio
async def test_weatherapi_collector_no_key():
    with patch("app.collectors.weatherapi.settings") as mock_settings:
        mock_settings.weatherapi_key = ""
        collector = WeatherAPICollector()
        results = await collector.fetch(LAT, LON)
        await collector.close()

    assert results == []


@pytest.mark.asyncio
@respx.mock
async def test_weatherapi_collector_handles_error():
    respx.get("https://api.weatherapi.com/v1/forecast.json").mock(
        return_value=httpx.Response(500)
    )

    with patch("app.collectors.weatherapi.settings") as mock_settings:
        mock_settings.weatherapi_key = "test-key"
        collector = WeatherAPICollector()
        with pytest.raises(httpx.HTTPStatusError):
            await collector.fetch(LAT, LON)
        await collector.close()


@pytest.mark.asyncio
@respx.mock
async def test_weatherapi_collector_empty_forecast():
    """An empty forecastday list should produce no results."""
    respx.get("https://api.weatherapi.com/v1/forecast.json").mock(
        return_value=httpx.Response(200, json={"forecast": {"forecastday": []}})
    )

    with patch("app.collectors.weatherapi.settings") as mock_settings:
        mock_settings.weatherapi_key = "test-key"
        collector = WeatherAPICollector()
        results = await collector.fetch(LAT, LON)
        await collector.close()

    assert results == []


# ---------------------------------------------------------------------------
# Visual Crossing
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@respx.mock
async def test_visual_crossing_collector():
    url_pattern = f"https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/{LAT},{LON}/{TODAY}/{TOMORROW}"
    respx.get(url_pattern).mock(
        return_value=httpx.Response(200, json={
            "days": [
                {"datetime": TODAY_STR, "tempmax": 27.5},
                {"datetime": TOMORROW_STR, "tempmax": 29.0},
            ]
        })
    )

    with patch("app.collectors.visual_crossing.settings") as mock_settings:
        mock_settings.visual_crossing_key = "test-key"
        collector = VisualCrossingCollector()
        results = await collector.fetch(LAT, LON)
        await collector.close()

    assert len(results) == 2
    assert all(r.source == "visual_crossing" for r in results)
    assert results[0].max_temp == 27.5
    assert results[1].max_temp == 29.0


@pytest.mark.asyncio
async def test_visual_crossing_collector_no_key():
    with patch("app.collectors.visual_crossing.settings") as mock_settings:
        mock_settings.visual_crossing_key = ""
        collector = VisualCrossingCollector()
        results = await collector.fetch(LAT, LON)
        await collector.close()

    assert results == []


@pytest.mark.asyncio
@respx.mock
async def test_visual_crossing_collector_handles_error():
    url_pattern = f"https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/{LAT},{LON}/{TODAY}/{TOMORROW}"
    respx.get(url_pattern).mock(
        return_value=httpx.Response(500)
    )

    with patch("app.collectors.visual_crossing.settings") as mock_settings:
        mock_settings.visual_crossing_key = "test-key"
        collector = VisualCrossingCollector()
        with pytest.raises(httpx.HTTPStatusError):
            await collector.fetch(LAT, LON)
        await collector.close()


@pytest.mark.asyncio
@respx.mock
async def test_visual_crossing_collector_empty_days():
    """An empty days list should produce no results."""
    url_pattern = f"https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/{LAT},{LON}/{TODAY}/{TOMORROW}"
    respx.get(url_pattern).mock(
        return_value=httpx.Response(200, json={"days": []})
    )

    with patch("app.collectors.visual_crossing.settings") as mock_settings:
        mock_settings.visual_crossing_key = "test-key"
        collector = VisualCrossingCollector()
        results = await collector.fetch(LAT, LON)
        await collector.close()

    assert results == []


# ---------------------------------------------------------------------------
# BaseCollector contract
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_collector_custom_client():
    """Collectors should accept an injected httpx client."""
    custom_client = httpx.AsyncClient(timeout=5)
    collector = OpenMeteoCollector(client=custom_client)
    assert collector._client is custom_client
    await collector.close()
