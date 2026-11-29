"""How warm the floor asks the boiler to be, worked out from what already happened.

Pure: no Home Assistant. For every temperature the boiler was asked, the floor water
(the manifold supply) is averaged over the time a loop was open and the pump ran,
after a short settling time. The floor then asks the lowest temperature that still
gives (nearly) the warmest floor water. See the hub design 2026-11-29-floor-request.
"""

from __future__ import annotations

from dataclasses import dataclass

SETTLE_S = 300  # after the asked value changes or a loop opens
MIN_HOURS = 1 / 3  # a temperature counts with at least 20 min of data
TOLERANCE = 0.5  # within this of the warmest floor water is "as warm"
RISING = 0.3  # the top gave at least this much more than the one below: still rising
VALVE_GAP = 3.0  # warmest floor water this far under the mixing setting: the valve is the limit
CHECK_STEP_S = 1800

Series = list[tuple[float, object]]


@dataclass(frozen=True)
class Level:
    asked: int
    supply: float
    hours: float


@dataclass(frozen=True)
class Decision:
    flow: float
    state: str  # worked_out | rising | collecting | valve_limit
    chosen: int | None
    best: float | None


def _at(points: Series, t: float, i: int) -> tuple[object, int]:
    """The value at time t, walking forward from index i (points sorted by time)."""
    value = points[i - 1][1] if i else None
    while i < len(points) and points[i][0] <= t:
        value = points[i][1]
        i += 1
    return value, i


def levels_from(asked: Series, supply: Series, open_: Series, pump: Series | None,
                start: float, end: float, settle_s: float = SETTLE_S) -> list[Level]:
    """Time-weighted floor water per asked temperature, between start and end."""
    names = {"asked": asked, "supply": supply, "open": open_}
    if pump is not None:
        names["pump"] = pump
    cuts = sorted({start, end, *(t for pts in names.values() for t, _ in pts if start < t < end)})
    idx = {k: 0 for k in names}
    cur: dict[str, object] = {}
    sums: dict[int, list[float]] = {}
    last_asked = None
    calm_from = start  # settling ends here
    was_open = False
    for i, t in enumerate(cuts[:-1]):
        t_next = cuts[i + 1]
        for k, pts in names.items():
            while idx[k] < len(pts) and pts[idx[k]][0] <= t:
                cur[k] = pts[idx[k]][1]
                if k == "asked" and pts[idx[k]][1] is not None and pts[idx[k]][0] >= start:
                    a = round(float(pts[idx[k]][1]))
                    if a != last_asked:
                        calm_from = max(calm_from, pts[idx[k]][0] + settle_s)
                idx[k] += 1
        a = cur.get("asked")
        if a is not None:
            last_asked = round(float(a))
        is_open = cur.get("open") is True
        if is_open and not was_open:
            calm_from = max(calm_from, t + settle_s)
        was_open = is_open
        sup = cur.get("supply")
        if a is None or sup is None or not is_open or ("pump" in names and cur.get("pump") is not True):
            continue
        lo = max(t, calm_from)
        if t_next <= lo:
            continue
        acc = sums.setdefault(round(float(a)), [0.0, 0.0])
        acc[0] += float(sup) * (t_next - lo)
        acc[1] += t_next - lo
    return [Level(k, round(v[0] / v[1], 2), round(v[1] / 3600, 2)) for k, v in sorted(sums.items()) if v[1] > 0]


def numbers(points: list[tuple[float, str]]) -> Series:
    out: Series = []
    for t, state in points:
        try:
            v = float(state)
        except (TypeError, ValueError):
            v = None
        out.append((t, v if v is None or v == v else None))
    return out


def flags(points: list[tuple[float, str]], on: tuple[str, ...] = ("on",)) -> Series:
    return [(t, None if state in ("unknown", "unavailable", "") else state in on) for t, state in points]


def any_open(valves: list[list[tuple[float, str]]]) -> Series:
    """One series: True while any loop valve reports open."""
    now: dict[int, bool] = {}
    out: Series = []
    for t, k, state in sorted((t, k, s) for k, pts in enumerate(valves) for t, s in pts):
        now[k] = state == "open"
        value = any(now.values())
        if not out or out[-1][1] != value:
            out.append((t, value))
    return out


RISING_STEP = 2  # while still rising, go at most this far above the one below


def decide(levels: list[Level], mixing: float, start: float, ceiling: float,
           min_hours: float = MIN_HOURS, previous: float | None = None) -> Decision:
    """previous: the last decision, kept while there is too little to compare. The floor's own
    request crowds out lower temperatures, so they age out of the window; going back to the
    starting point then would bring the cold floor back."""
    floor = mixing + 1

    def clamp(v: float) -> float:
        return min(max(v, floor), ceiling)

    seen = [lv for lv in levels if lv.hours >= min_hours]
    if len(seen) < 2:
        keep = previous if previous is not None else start
        return Decision(clamp(keep), "collecting", None, max((lv.supply for lv in seen), default=None))
    best = max(lv.supply for lv in seen)
    top, below = seen[-1], seen[-2]
    if top.supply - below.supply >= RISING:
        # A gap (radiators ran the boiler much hotter) says nothing about what lies between: step up.
        chosen, state = min(top.asked, below.asked + RISING_STEP), "rising"
    else:
        chosen, state = min(lv.asked for lv in seen if lv.supply >= best - TOLERANCE), "worked_out"
    if best < mixing - VALVE_GAP:
        state = "valve_limit"
    return Decision(clamp(chosen), state, chosen, best)


def check_plan(current: float, mixing: float, ceiling: float) -> list[int]:
    """Five temperatures around the current request, kept between the valve + 1 and the ceiling."""
    lo, hi = mixing + 1, ceiling
    return sorted({round(min(max(current + d, lo), hi)) for d in (-4, -2, 0, 2, 4)})
