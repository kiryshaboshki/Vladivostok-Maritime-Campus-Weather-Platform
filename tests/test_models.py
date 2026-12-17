from generator.models import (
    StormWarningLevel,
    WeatherType,
    compute_storm_warning_level,
)


def test_weather_type_ids_match_clickhouse_dim() -> None:
    assert WeatherType.CLEAR.type_id == 1
    assert WeatherType.CLOUDY.type_id == 2
    assert WeatherType.FOG.type_id == 3
    assert WeatherType.RAIN.type_id == 4
    assert WeatherType.SNOW.type_id == 5
    assert WeatherType.STORM.type_id == 6


def test_compute_storm_warning_level_thresholds() -> None:
    assert compute_storm_warning_level(10.0, 1013.0) == StormWarningLevel.GREEN
    assert compute_storm_warning_level(15.0, 1010.0) == StormWarningLevel.YELLOW
    assert compute_storm_warning_level(21.5, 1005.0) == StormWarningLevel.ORANGE
    assert compute_storm_warning_level(25.0, 1005.0) == StormWarningLevel.RED
    assert compute_storm_warning_level(12.0, 975.0) == StormWarningLevel.RED
