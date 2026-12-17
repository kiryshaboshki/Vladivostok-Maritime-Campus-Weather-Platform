"""ClickHouse-реализация репозитория под Star Schema платформы."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast

import clickhouse_connect

from generator.config import ClickHouseSettings
from generator.models import Station, WeatherReading

from .base import Repository

_STATIONS_COLUMNS = [
    "station_id",
    "name",
    "city",
    "latitude",
    "longitude",
    "altitude_m",
]

_READINGS_COLUMNS = [
    "station_id",
    "weather_type_id",
    "timestamp",
    "temperature_c",
    "humidity_pct",
    "pressure_hpa",
    "wind_speed_ms",
    "wind_gust_ms",
    "wind_direction_deg",
    "feels_like_c",
    "storm_warning_level",
    "is_anomaly",
]


class ClickHouseRepository(Repository):
    """Пишет батчи телеметрии в ClickHouse через HTTP (clickhouse-connect)."""

    def __init__(self, settings: ClickHouseSettings) -> None:
        self._settings = settings
        self._client: Any | None = None

    def _conn(self) -> Any:
        if self._client is None:
            self._client = clickhouse_connect.get_client(
                host=self._settings.host,
                port=self._settings.port,
                username=self._settings.user,
                password=self._settings.password,
            )
        return self._client

    def ensure_schema(self) -> None:
        """Идемпотентно гарантирует наличие БД и базовых таблиц Star Schema."""
        db = self._settings.database
        conn = self._conn()
        conn.command(f"CREATE DATABASE IF NOT EXISTS {db}")
        conn.command(
            f"""
            CREATE TABLE IF NOT EXISTS {db}.dim_stations (
                station_id UInt32,
                name String,
                city String,
                latitude Float64,
                longitude Float64,
                altitude_m Float64
            ) ENGINE = MergeTree
            ORDER BY station_id
            """
        )
        conn.command(
            f"""
            CREATE TABLE IF NOT EXISTS {db}.fact_weather_readings (
                station_id UInt32,
                weather_type_id UInt8,
                timestamp DateTime64(3, 'UTC'),
                temperature_c Float64,
                humidity_pct Float64,
                pressure_hpa Float64,
                wind_speed_ms Float64,
                wind_gust_ms Float64,
                wind_direction_deg Float64,
                feels_like_c Float64,
                storm_warning_level LowCardinality(String),
                is_anomaly UInt8
            ) ENGINE = MergeTree
            PARTITION BY toYYYYMM(timestamp)
            ORDER BY (station_id, timestamp)
            """
        )

    def upsert_stations(self, stations: list[Station]) -> None:
        """Идемпотентная перезапись справочника станций без дубликатов."""
        if not stations:
            return
        db = self._settings.database
        conn = self._conn()
        ids = ", ".join(str(s.station_id) for s in stations)
        conn.command("SET mutations_sync = 1")
        conn.command(f"ALTER TABLE {db}.dim_stations DELETE WHERE station_id IN ({ids})")
        rows = [
            (
                s.station_id,
                s.name,
                s.city,
                s.latitude,
                s.longitude,
                s.altitude_m,
            )
            for s in stations
        ]
        conn.insert(
            f"{db}.dim_stations",
            rows,
            column_names=_STATIONS_COLUMNS,
        )

    def insert_readings(self, readings: list[WeatherReading]) -> None:
        """Батчевая вставка показаний в fact_weather_readings."""
        rows = [
            (
                r.station_id,
                r.weather_type.type_id,
                r.timestamp,
                r.temperature_c,
                r.humidity_pct,
                r.pressure_hpa,
                r.wind_speed_ms,
                r.wind_gust_ms,
                r.wind_direction_deg,
                r.feels_like_c,
                r.storm_warning_level.value,
                int(r.is_anomaly),
            )
            for r in readings
        ]
        if rows:
            self._conn().insert(
                f"{self._settings.database}.fact_weather_readings",
                rows,
                column_names=_READINGS_COLUMNS,
            )

    def max_timestamp(self) -> datetime | None:
        """Максимальный таймстемп показаний для возобновления бэкфилла без дублей."""
        result = self._conn().query(
            f"SELECT max(timestamp) FROM {self._settings.database}.fact_weather_readings"
        )
        value = result.result_rows[0][0]
        if value is None:
            return None
        dt = cast(datetime, value)
        if dt.year <= 1970:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt
