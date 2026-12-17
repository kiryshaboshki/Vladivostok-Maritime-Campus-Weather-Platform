import random
import threading
from datetime import UTC, datetime, timedelta

from generator.config import ClickHouseSettings, GeneratorSettings, Settings
from generator.generation.anomalies import AnomalyPolicy
from generator.generation.catalog import StationCatalog
from generator.generation.weather import BatchGenerator
from generator.repository.in_memory import InMemoryRepository
from generator.retry import RetryError, RetryPolicy
from generator.service.generator import GeneratorService


def test_service_backfill_resumes_without_duplicates() -> None:
    start = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    now = start + timedelta(minutes=10)

    settings = Settings(
        generator=GeneratorSettings(
            batch_size=5,
            backfill_start=start.isoformat(),
            backfill_step_seconds=60.0,
            cities="FEFU Campus,Russky Bridge",
        ),
        clickhouse=ClickHouseSettings(),
    )
    catalog = StationCatalog(settings.generator.city_list)
    repo = InMemoryRepository()
    stop_event = threading.Event()
    stop_event.set()  # остановиться сразу после бэкфилла

    # Запускаем первый бэкфилл на 10 минут (шаг 1 минута => 11 точек)
    stop_after_backfill = threading.Event()

    class _Clock:
        def __call__(self) -> datetime:
            return now

    batch_gen = BatchGenerator(catalog, 42, AnomalyPolicy(0.0, 1.0, random.Random(42)))
    svc = GeneratorService(
        settings=settings,
        batch_generator=batch_gen,
        repository=repo,
        retry=RetryPolicy(2, 0.0, 0.0),
        stop_event=stop_after_backfill,
        clock=_Clock(),
        sleep=lambda _: stop_after_backfill.set(),
    )
    svc.run()
    assert len(repo.stations) == 2
    assert len(repo.readings) == 11
    assert repo.max_timestamp() == now

    # Повторный запуск с тем же now не должен добавлять дубликатов
    stop_again = threading.Event()
    svc2 = GeneratorService(
        settings=settings,
        batch_generator=batch_gen,
        repository=repo,
        retry=RetryPolicy(2, 0.0, 0.0),
        stop_event=stop_again,
        clock=_Clock(),
        sleep=lambda _: stop_again.set(),
    )
    svc2.run()
    assert len(repo.readings) == 11


def test_retry_policy_raises_after_max_attempts() -> None:
    policy = RetryPolicy(max_attempts=3, base_delay=0.0, max_delay=0.0, sleep=lambda _: None)
    calls = 0

    def always_fail() -> None:
        nonlocal calls
        calls += 1
        raise RuntimeError("db down")

    try:
        policy.execute(always_fail)
        raise AssertionError("Expected RetryError")
    except RetryError:
        assert calls == 3
