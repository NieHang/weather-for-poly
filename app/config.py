from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class CityCoords:
    def __init__(self, lat: float, lon: float):
        self.lat = lat
        self.lon = lon


CITIES: dict[str, CityCoords] = {
    "shanghai": CityCoords(lat=31.1434, lon=121.8052),  # ZSPD (浦东机场)
}

DEFAULT_CITY = "shanghai"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    owm_api_key: str = ""
    weatherapi_key: str = ""
    visual_crossing_key: str = ""
    accuweather_api_key: str = ""
    tomorrow_io_api_key: str = ""
    wunderground_api_key: str = "e1f10a1e78da46f5b10a1e78da96f525"

    http_proxy: str = ""
    trust_env_proxy: bool = True

    db_path: str = "data/weather.db"

    collect_hours: list[int] = [6, 12, 18]


settings = Settings()
