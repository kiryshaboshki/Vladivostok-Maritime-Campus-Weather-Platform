"""Генератор показаний метеостанций Приморья и пакетная генерация."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from generator.models import (
    Station,
    WeatherReading,
    WeatherType,
    compute_storm_warning_level,
)

from .anomalies import AnomalyKind, AnomalyPolicy
from .catalog import StationCatalog
from .metrics import (
    ClimateProfile,
    HumiditySampler,
    MetricSampler,
    PressureSampler,
    ReadingContext,
    TemperatureSampler,
    WindDirectionSampler,
    WindSpeedSampler,
    compute_wind_chill_c,
)


class _WeatherTypePicker:
    """Детерминированная эвристика выбора категории погоды."""

    def pick(
        self,
        ctx: ReadingContext,
        humidity: float,
        pressure: float,
        wind_gust: float,
        anomaly: AnomalyKind | None,
        rng: random.Random,
    ) -> WeatherType:
        if anomaly in (AnomalyKind.WIND_GUST, AnomalyKind.TYPHOON) or wind_gust >= 23.0:
            return WeatherType.STORM
        if anomaly == AnomalyKind.ICE_RAIN:
            return WeatherType.RAIN
        if anomaly == AnomalyKind.PRESSURE_DROP or pressure < 998.0:
            return WeatherType.RAIN

        if humidity > 78.0 and rng.random() < 0.35:
            return WeatherType.SNOW if ctx.temperature_c <= 0.0 else WeatherType.RAIN
        if humidity > 83.0 and wind_gust < 4.0:
            return WeatherType.FOG
        if humidity < 62.0:
            return WeatherType.CLEAR
        return WeatherType.CLOUDY


class WeatherReadingGenerator:
    """Генерирует реалистичное показание станции в заданный момент времени."""

    def __init__(
        self,
        station: Station,
        profile: ClimateProfile,
        anomaly_policy: AnomalyPolicy,
        rng: random.Random,
    ) -> None:
        self._station = station
        self._rng = rng
        self._anomaly_policy = anomaly_policy
        self._temp: MetricSampler = TemperatureSampler(profile)
        self._humidity: MetricSampler = HumiditySampler(profile)
        self._pressure: MetricSampler = PressureSampler(profile)
        self._wind: MetricSampler = WindSpeedSampler(profile)
        self._direction: MetricSampler = WindDirectionSampler(profile)
        self._weather_type = _WeatherTypePicker()

    @property
    def station(self) -> Station:
        return self._station

    def generate(self, at: datetime) -> WeatherReading:
        anomaly = self._anomaly_policy.decide()
        rng = self._rng

        ctx = ReadingContext(at=at, temperature_c=0.0)
        temperature = self._temp.sample(ctx, rng)
        temperature = self._apply_temperature_anomaly(temperature, anomaly)

        ctx = ReadingContext(at=at, temperature_c=temperature)
        humidity = self._apply_humidity_anomaly(self._humidity.sample(ctx, rng), anomaly)
        pressure = self._apply_pressure_anomaly(self._pressure.sample(ctx, rng), anomaly)
        wind = self._apply_wind_anomaly(self._wind.sample(ctx, rng), anomaly)
        wind_gust = self._compute_wind_gust(wind, anomaly)
        direction = self._direction.sample(ctx, rng)

        feels_like = compute_wind_chill_c(temperature, wind_gust)
        storm_level = compute_storm_warning_level(wind_gust, pressure)
        weather_type = self._weather_type.pick(
            ctx, humidity, pressure, wind_gust, anomaly, rng
        )

        return WeatherReading(
            station_id=self._station.station_id,
            timestamp=at,
            temperature_c=temperature,
            humidity_pct=humidity,
            pressure_hpa=pressure,
            wind_speed_ms=wind,
            wind_gust_ms=wind_gust,
            wind_direction_deg=direction,
            feels_like_c=feels_like,
            weather_type=weather_type,
            storm_warning_level=storm_level,
            is_anomaly=anomaly is not None,
        )

    def _apply_temperature_anomaly(
        self, value: float, anomaly: AnomalyKind | None
    ) -> float:
        strength = self._anomaly_policy.strength
        if anomaly == AnomalyKind.HEAT_WAVE:
            return round(value + strength * self._rng.uniform(4.5, 7.5), 2)
        if anomaly == AnomalyKind.COLD_SNAP:
            return round(value - strength * self._rng.uniform(4.5, 7.5), 2)
        if anomaly == AnomalyKind.ICE_RAIN:
            return round(self._rng.uniform(-1.5, 0.5), 2)
        return value

    def _apply_humidity_anomaly(
        self, value: float, anomaly: AnomalyKind | None
    ) -> float:
        if anomaly in (AnomalyKind.ICE_RAIN, AnomalyKind.TYPHOON):
            return round(self._rng.uniform(95.0, 100.0), 2)
        return value

    def _apply_pressure_anomaly(
        self, value: float, anomaly: AnomalyKind | None
    ) -> float:
        if anomaly == AnomalyKind.PRESSURE_DROP:
            drop = self._anomaly_policy.strength * self._rng.uniform(8.0, 18.0)
            return round(max(950.0, value - drop), 2)
        if anomaly == AnomalyKind.TYPHOON:
            return round(self._rng.uniform(955.0, 974.0), 2)
        return value

    def _apply_wind_anomaly(self, value: float, anomaly: AnomalyKind | None) -> float:
        if anomaly == AnomalyKind.WIND_GUST:
            boosted = value * self._anomaly_policy.strength * self._rng.uniform(1.3, 2.0)
            return round(min(40.0, boosted), 2)
        if anomaly == AnomalyKind.TYPHOON:
            return round(self._rng.uniform(22.0, 32.0), 2)
        return value

    def _compute_wind_gust(self, wind: float, anomaly: AnomalyKind | None) -> float:
        factor = self._rng.uniform(1.25, 1.65)
        if anomaly in (AnomalyKind.WIND_GUST, AnomalyKind.TYPHOON):
            factor = self._rng.uniform(1.45, 1.95)
        return round(min(55.0, wind * factor), 2)


class BatchGenerator:
    """Производит пачку показаний по всем станциям за окно времени."""

    def __init__(
        self,
        catalog: StationCatalog,
        seed: int,
        anomaly_policy: AnomalyPolicy,
    ) -> None:
        self._stations = catalog.stations()
        rng = random.Random(seed)
        self._generators = [
            WeatherReadingGenerator(
                station=station,
                profile=catalog.climate_for(station),
                anomaly_policy=anomaly_policy,
                rng=rng,
            )
            for station in self._stations
        ]

    @property
    def stations(self) -> list[Station]:
        return list(self._stations)

    def generate_batch(
        self, at: datetime, size: int, step_seconds: float = 1.0
    ) -> list[WeatherReading]:
        """Генерирует батч показаний, заканчивающийся в момент ``at``."""
        if not self._generators or size <= 0:
            return []
        start = at - timedelta(seconds=(size - 1) * step_seconds)
        return self.generate_sequence(start, size, step_seconds)

    def generate_sequence(
        self, start: datetime, size: int, step_seconds: float = 1.0
    ) -> list[WeatherReading]:
        """Генерирует последовательность показаний, начиная с ``start``."""
        if not self._generators or size <= 0:
            return []
        readings: list[WeatherReading] = []
        n = len(self._generators)
        for index in range(size):
            moment = start + timedelta(seconds=index * step_seconds)
            readings.append(self._generators[index % n].generate(moment))
        return readings
