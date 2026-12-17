import random
from datetime import UTC, datetime

from generator.generation.anomalies import AnomalyPolicy
from generator.generation.catalog import StationCatalog
from generator.generation.weather import BatchGenerator


def test_primorye_catalog_has_six_stations() -> None:
    cities = [
        "FEFU Campus",
        "Russky Bridge",
        "Tokarevsky Lighthouse",
        "Vladivostok Center",
        "Knevichi Airport",
        "Ussuriysk",
    ]
    stations = StationCatalog(cities).stations()
    assert len(stations) == 6
    assert stations[0].station_id == 1
    assert "ДВФУ" in stations[0].name
    assert stations[1].station_id == 2
    assert stations[1].altitude_m == 70.0


def test_batch_generation_is_deterministic() -> None:
    catalog = StationCatalog(["FEFU Campus", "Russky Bridge"])
    dt = datetime(2025, 6, 1, 12, 0, tzinfo=UTC)

    g1 = BatchGenerator(
        catalog, seed=42, anomaly_policy=AnomalyPolicy(0.05, 3.0, random.Random(42))
    )
    g2 = BatchGenerator(
        catalog, seed=42, anomaly_policy=AnomalyPolicy(0.05, 3.0, random.Random(42))
    )

    b1 = g1.generate_sequence(dt, size=20, step_seconds=60.0)
    b2 = g2.generate_sequence(dt, size=20, step_seconds=60.0)

    assert b1 == b2
    assert all(r.wind_gust_ms >= r.wind_speed_ms for r in b1)
