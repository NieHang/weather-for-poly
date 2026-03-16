from __future__ import annotations

import abc
from dataclasses import dataclass
from datetime import date

import httpx

from app.config import settings


def _build_httpx_client(**overrides: object) -> httpx.AsyncClient:
    """Create an httpx client with proxy / redirect settings from config."""
    kwargs: dict[str, object] = {
        "timeout": 30,
        "follow_redirects": True,
        "trust_env": settings.trust_env_proxy,
    }
    if settings.http_proxy:
        kwargs["proxy"] = settings.http_proxy
    kwargs.update(overrides)
    return httpx.AsyncClient(**kwargs)


@dataclass
class ForecastResult:
    source: str
    model: str
    target_date: date
    max_temp: float


class BaseCollector(abc.ABC):
    """Abstract base for all weather data collectors."""

    source_name: str = ""

    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client or _build_httpx_client()

    @abc.abstractmethod
    async def fetch(self, lat: float, lon: float) -> list[ForecastResult]:
        """Fetch today & tomorrow max-temp forecasts. Returns a list of ForecastResult."""
        ...

    async def close(self) -> None:
        await self._client.aclose()
