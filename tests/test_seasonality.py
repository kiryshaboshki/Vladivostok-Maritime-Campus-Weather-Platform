from datetime import UTC, datetime

from generator.generation.seasonality import annual_factor, diurnal_factor


def test_diurnal_cycle_extremes() -> None:
    day_peak = datetime(2025, 7, 15, 15, 0, tzinfo=UTC)
    night_min = datetime(2025, 7, 15, 3, 0, tzinfo=UTC)
    assert diurnal_factor(day_peak) > 0.99
    assert diurnal_factor(night_min) < -0.99


def test_annual_cycle_extremes() -> None:
    summer = datetime(2025, 7, 15, 12, 0, tzinfo=UTC)
    winter = datetime(2025, 1, 15, 12, 0, tzinfo=UTC)
    assert annual_factor(summer) > 0.99
    assert annual_factor(winter) < -0.99
