"""The daily numbers History shows: open minutes per loop, pump minutes, kWh ≈. Pure."""

from __future__ import annotations

from dataclasses import dataclass, field, replace


@dataclass(frozen=True)
class DayStats:
    date: str
    open_min: dict[int, float] = field(default_factory=dict)
    pump_min: float = 0.0
    kwh: float | None = None


def accumulate(day: DayStats, dt_s: float, open_loops: set[int], pump_on: bool, kw: float | None) -> DayStats:
    minutes = dt_s / 60
    open_min = dict(day.open_min)
    for n in open_loops:
        open_min[n] = open_min.get(n, 0.0) + minutes
    kwh = day.kwh
    if kw is not None:
        kwh = (kwh or 0.0) + kw * dt_s / 3600
    return replace(day, open_min=open_min, pump_min=day.pump_min + (minutes if pump_on else 0.0), kwh=kwh)
