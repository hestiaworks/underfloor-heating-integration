"""When the manifold pump runs. Pure.

It starts `start_s` after the first valve begins opening (an actuator needs 2–4 min,
and pushing against shut valves helps nobody), and stops `stop_s` after the last
valve has finished closing. The summer exercise runs it throughout.
"""

from __future__ import annotations


def pump_wanted(valves: dict[int, str], opened_at: float | None, all_closed_at: float | None, now: float,
                start_s: float, stop_s: float, exercise: bool) -> bool:
    if exercise:
        return True
    states = set(valves.values())
    if states & {"open", "opening", "unknown"}:  # an unknown valve may be open: keep circulating
        return opened_at is not None and now - opened_at >= start_s
    if "closing" in states:
        return True
    return all_closed_at is not None and now - all_closed_at < stop_s
