"""Flow and heat, from the rotameter readings. Everything here is "≈ estimate". Pure.

A loop's flow with k loops open is interpolated between the reading with one loop
open (k = 1) and the reading with all six open (k = 6), both at the pump's state:
its set speed, or pump off while the plug is off. Every loop is taken to flow alike.
"""

from __future__ import annotations

from .const import KW_PER_LPM_K
from .model import Settings, speed_key


def loop_flow(s: Settings, open_count: int, pump_on: bool | None) -> float | None:
    key = speed_key(s, pump_on)
    one, all_ = s.flow_one.get(key), s.flow_all.get(key)
    if one is None:
        return None
    if all_ is None:
        return one
    k = min(max(open_count, 1), 6)
    return one + (all_ - one) * (k - 1) / 5


def heat_kw(flows: dict[int, float], supply: float | None, ret: float | None) -> float | None:
    if supply is None or ret is None:
        return None
    return sum(flows.values()) * (supply - ret) * KW_PER_LPM_K


def shares(flows: dict[int, float]) -> dict[int, int]:
    """Each loop's percent of the open flow, summing to exactly 100."""
    total = sum(flows.values())
    if not flows or total <= 0:
        return {}
    raw = {n: f / total * 100 for n, f in flows.items()}
    out = {n: int(v) for n, v in raw.items()}
    for n in sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)[: 100 - sum(out.values())]:
        out[n] += 1
    return out
