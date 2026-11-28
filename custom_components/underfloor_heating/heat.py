"""Flow and heat, from the rotameter readings. Everything here is "≈ estimate". Pure.

A loop's flow with k loops open is interpolated between its reading alone (k = 1)
and its reading with all six open (k = 6).
"""

from __future__ import annotations

from .const import KW_PER_LPM_K
from .model import Loop


def loop_flow(loop: Loop, open_count: int) -> float | None:
    if loop.flow_alone is None:
        return None
    if loop.flow_all is None:
        return loop.flow_alone
    k = min(max(open_count, 1), 6)
    return loop.flow_alone + (loop.flow_all - loop.flow_alone) * (k - 1) / 5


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
