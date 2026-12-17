"""Сезонные циклы: суточная и годовая динамика как чистые функции времени.

Генерация метрик строится из компонент:
    значение = базовый климат + годовая сезонность + суточная сезонность + шум.
"""

from __future__ import annotations

import math
from datetime import datetime


def diurnal_factor(at: datetime) -> float:
    """Суточный множитель: пик около 15:00, минимум около 03:00."""
    hour = at.hour + at.minute / 60.0 + at.second / 3600.0
    return math.cos(2.0 * math.pi * (hour - 15.0) / 24.0)


def annual_factor(at: datetime) -> float:
    """Годовой множитель для северного полушария (пик ~15 июля)."""
    day_of_year = float(at.timetuple().tm_yday)
    return math.cos(2.0 * math.pi * (day_of_year - 196.0) / 365.25)
