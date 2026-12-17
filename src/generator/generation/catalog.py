"""Справочник метеостанций Приморского края и кампуса ДВФУ."""

from __future__ import annotations

from dataclasses import dataclass

from generator.models import Station

from .metrics import ClimateProfile

_GENERIC = ClimateProfile(
    mean_annual_temp_c=5.0,
    annual_temp_amplitude_c=22.0,
    daily_temp_amplitude_c=6.5,
    humidity_base_pct=75.0,
)


@dataclass(frozen=True, slots=True)
class _Template:
    key: str
    display_name: str
    city: str
    latitude: float
    longitude: float
    altitude_m: float
    climate: ClimateProfile


_TEMPLATES: dict[str, _Template] = {
    "FEFU Campus": _Template(
        key="FEFU Campus",
        display_name="Кампус ДВФУ (Бухта Аякс)",
        city="о. Русский",
        latitude=43.0282,
        longitude=131.8926,
        altitude_m=28.0,
        climate=ClimateProfile(
            mean_annual_temp_c=4.9,
            annual_temp_amplitude_c=20.0,
            daily_temp_amplitude_c=5.5,
            humidity_base_pct=82.0,
            pressure_base_hpa=1012.0,
            wind_base_ms=6.5,
        ),
    ),
    "Russky Bridge": _Template(
        key="Russky Bridge",
        display_name="Пилон Русского моста",
        city="Владивосток",
        latitude=43.0631,
        longitude=131.9082,
        altitude_m=70.0,
        climate=ClimateProfile(
            mean_annual_temp_c=4.5,
            annual_temp_amplitude_c=19.5,
            daily_temp_amplitude_c=5.0,
            humidity_base_pct=80.0,
            pressure_base_hpa=1011.0,
            wind_base_ms=9.5,
        ),
    ),
    "Tokarevsky Lighthouse": _Template(
        key="Tokarevsky Lighthouse",
        display_name="Токаревский маяк",
        city="Владивосток",
        latitude=43.0725,
        longitude=131.8427,
        altitude_m=12.0,
        climate=ClimateProfile(
            mean_annual_temp_c=5.1,
            annual_temp_amplitude_c=19.0,
            daily_temp_amplitude_c=5.0,
            humidity_base_pct=81.0,
            pressure_base_hpa=1012.5,
            wind_base_ms=8.0,
        ),
    ),
    "Vladivostok Center": _Template(
        key="Vladivostok Center",
        display_name="Владивосток (Бухта Золотой Рог)",
        city="Владивосток",
        latitude=43.1155,
        longitude=131.8855,
        altitude_m=35.0,
        climate=ClimateProfile(
            mean_annual_temp_c=5.4,
            annual_temp_amplitude_c=21.0,
            daily_temp_amplitude_c=6.0,
            humidity_base_pct=75.0,
            pressure_base_hpa=1012.5,
            wind_base_ms=5.5,
        ),
    ),
    "Knevichi Airport": _Template(
        key="Knevichi Airport",
        display_name="Аэропорт Кневичи (VVO)",
        city="Артём",
        latitude=43.3990,
        longitude=132.1480,
        altitude_m=14.0,
        climate=ClimateProfile(
            mean_annual_temp_c=4.2,
            annual_temp_amplitude_c=24.0,
            daily_temp_amplitude_c=8.0,
            humidity_base_pct=73.0,
            pressure_base_hpa=1013.0,
            wind_base_ms=5.0,
        ),
    ),
    "Ussuriysk": _Template(
        key="Ussuriysk",
        display_name="Метеостанция Уссурийск",
        city="Уссурийск",
        latitude=43.8029,
        longitude=131.9458,
        altitude_m=32.0,
        climate=ClimateProfile(
            mean_annual_temp_c=3.8,
            annual_temp_amplitude_c=27.5,
            daily_temp_amplitude_c=9.5,
            humidity_base_pct=68.0,
            pressure_base_hpa=1014.0,
            wind_base_ms=3.5,
        ),
    ),
}


class StationCatalog:
    """Фабрика станций по списку локаций из конфигурации."""

    def __init__(self, cities: list[str]) -> None:
        self._templates = [self._resolve(city) for city in cities]

    @staticmethod
    def _resolve(city: str) -> _Template:
        if city in _TEMPLATES:
            return _TEMPLATES[city]
        return _Template(
            key=city,
            display_name=f"{city} Station",
            city=city,
            latitude=43.1,
            longitude=131.9,
            altitude_m=50.0,
            climate=_GENERIC,
        )

    def stations(self) -> list[Station]:
        return [
            Station(
                station_id=index,
                name=t.display_name,
                city=t.city,
                latitude=t.latitude,
                longitude=t.longitude,
                altitude_m=t.altitude_m,
            )
            for index, t in enumerate(self._templates, start=1)
        ]

    def climate_for(self, station: Station) -> ClimateProfile:
        for t in self._templates:
            if t.display_name == station.name:
                return t.climate
        return _GENERIC
