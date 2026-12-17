"""Доменные модели предметной области «погодная станция» (Приморье и ДВФУ).

Модели — «чистые» объекты без знания о БД и способе генерации. Это ядро
домена, вокруг которого строятся остальные слои (генерация, репозитории, сервис).
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime


class WeatherType(enum.StrEnum):
    """Категория погоды — измерение для аналитики и связи с dim_weather_conditions."""

    CLEAR = "clear"
    CLOUDY = "cloudy"
    FOG = "fog"
    RAIN = "rain"
    SNOW = "snow"
    STORM = "storm"

    @property
    def type_id(self) -> int:
        """Идентификатор в таблице-справочнике dim_weather_conditions."""
        return _WEATHER_TYPE_IDS[self]


_WEATHER_TYPE_IDS: dict[WeatherType, int] = {
    WeatherType.CLEAR: 1,
    WeatherType.CLOUDY: 2,
    WeatherType.FOG: 3,
    WeatherType.RAIN: 4,
    WeatherType.SNOW: 5,
    WeatherType.STORM: 6,
}


class StormWarningLevel(enum.StrEnum):
    """Производный уровень штормовой опасности (вычисляется по факту замеров)."""

    GREEN = "GREEN"
    YELLOW = "YELLOW"
    ORANGE = "ORANGE"
    RED = "RED"


def compute_storm_warning_level(
    wind_gust_ms: float, pressure_hpa: float
) -> StormWarningLevel:
    """Рассчитывает уровень штормовой угрозы для мостов по порывам ветра и давлению."""
    if wind_gust_ms >= 25.0 or pressure_hpa <= 980.0:
        return StormWarningLevel.RED
    if wind_gust_ms >= 20.0:
        return StormWarningLevel.ORANGE
    if wind_gust_ms >= 15.0:
        return StormWarningLevel.YELLOW
    return StormWarningLevel.GREEN


@dataclass(frozen=True, slots=True)
class Station:
    """Справочная запись метеостанции (измерение dim_stations)."""

    station_id: int
    name: str
    city: str
    latitude: float
    longitude: float
    altitude_m: float


@dataclass(frozen=True, slots=True)
class WeatherReading:
    """Показание метеостанции в конкретный момент времени (факт)."""

    station_id: int
    timestamp: datetime
    temperature_c: float
    humidity_pct: float
    pressure_hpa: float
    wind_speed_ms: float
    wind_gust_ms: float
    wind_direction_deg: float
    feels_like_c: float
    weather_type: WeatherType
    storm_warning_level: StormWarningLevel
    is_anomaly: bool
