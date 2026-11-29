"""The manifold chart for any period, from the recorder.

Supply, return and the pump, one point per `chart_step` minutes, the same rule
the boiler's History chart uses.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util


def chart_step(minutes: float) -> int:
    days = minutes / 1440
    return 1 if days <= 2 else 5 if days <= 8 else 15 if days <= 31 else 60


def _value(key: str, state: str):
    if state in ("unknown", "unavailable", ""):
        return None
    if key == "pump":
        return state == "on"
    try:
        return float(state)
    except ValueError:
        return None


async def chart_for_period(hass: HomeAssistant, ids: dict[str, str | None], start: datetime, end: datetime
                           ) -> tuple[list[dict], int]:
    minutes = max(1, int((end - start).total_seconds() // 60))
    step = chart_step(minutes)
    if "recorder" not in hass.config.components:
        return [], step
    from homeassistant.components.recorder import get_instance
    from homeassistant.components.recorder.history import state_changes_during_period

    series: dict[str, list[tuple[float, object]]] = {}
    for key, entity_id in ids.items():
        if not entity_id:
            continue
        changes = await get_instance(hass).async_add_executor_job(
            state_changes_during_period, hass, start, end, entity_id, False, False, None, True)
        series[key] = [(max(st.last_updated.timestamp(), start.timestamp()), _value(key, st.state))
                       for st in changes.get(entity_id, [])]
    points = []
    idx = {k: 0 for k in series}
    cur: dict[str, object] = {}
    t = start.timestamp()
    stop = end.timestamp()
    while t < stop:
        t_end = min(t + step * 60, stop)
        vals: dict[str, list] = {k: [] for k in series}
        for key, pts in series.items():
            while idx[key] < len(pts) and pts[idx[key]][0] <= t_end:
                cur[key] = pts[idx[key]][1]
                vals[key].append(cur[key])
                idx[key] += 1
            if not vals[key] and key in cur:
                vals[key].append(cur[key])
        def mean(key):
            nums = [v for v in vals.get(key, []) if isinstance(v, float)]
            return round(sum(nums) / len(nums), 1) if nums else None
        if any(vals.values()):
            point = {"t": t_end, **{k: mean(k) for k in series if k != "pump"}}
            point.setdefault("sup", None)
            point.setdefault("ret", None)
            point["pump"] = any(v is True for v in vals.get("pump", []))
            points.append(point)
        t = t_end
    return points, step


async def raw_series(hass: HomeAssistant, ids: dict[str, str], start: datetime, end: datetime
                     ) -> dict[str, list[tuple[float, str]]]:
    """Recorded states per key, as (timestamp, state), starting with the state at `start`."""
    if "recorder" not in hass.config.components:
        return {}
    from homeassistant.components.recorder import get_instance
    from homeassistant.components.recorder.history import state_changes_during_period

    out: dict[str, list[tuple[float, str]]] = {}
    for key, entity_id in ids.items():
        changes = await get_instance(hass).async_add_executor_job(
            state_changes_during_period, hass, start, end, entity_id, True, False, None, True)
        out[key] = [(max(st.last_updated.timestamp(), start.timestamp()), st.state)
                    for st in changes.get(entity_id, [])]
    return out


def local_range(first, last) -> tuple[datetime, datetime]:
    start = dt_util.start_of_local_day(first)
    end = min(dt_util.start_of_local_day(last + timedelta(days=1)), dt_util.now())
    return start, end
