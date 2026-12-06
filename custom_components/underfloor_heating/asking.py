"""How warm the floor asks the boiler to be: Adaptive, watching the floor water.

Pure: no Home Assistant. The floor water (the manifold supply, after the mixing valve) is
averaged between checks, counting only while a loop is open and the pump runs, after a
short settling time. Each check applies five plain rules (the same sentences the Settings
page shows): step up while the floor water is short of wanted, take a step back when it
did not help (the mixing valve is the limit), hold inside the band and now and then try
one step lower, and step down at once when it is above the band.
See the hub design 2026-12-05-floor-water-adaptive.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from typing import Any

SETTLE_S = 300  # after the asked value changes or a loop opens
MIN_SHARE = 0.5  # a check needs at least half of its time counted, or it waits
KEEP_STEPS = 40
LIMIT_CHECKS = 2  # valve limit: no step up for this many checks, unless the loops or the floor water change


@dataclass(frozen=True)
class Adaptive:
    want: float
    close: float
    start: float
    low: float
    high: float
    step: float
    check_s: float
    lower_s: float
    gain: float


@dataclass(frozen=True)
class Step:
    t: float
    flow: float
    kind: str  # start | up | down | back | hold | limit | ceiling | lowest
    why: str


@dataclass(frozen=True)
class AdState:
    flow: float | None = None  # what is asked; None until the first loop opens
    phase: str = "idle"  # idle | settling | rising | holding | lower | valve_limit | changed | ceiling
    last_check: float | None = None  # the window runs from here
    calm_from: float = 0.0  # time before this does not count
    sum: float = 0.0  # supply × seconds counted in this window
    secs: float = 0.0
    last: float | None = None  # the floor water at the last check
    before: float | None = None  # the floor water just before the last step up
    stepped: str | None = None  # up | down | None: the last step, still to be judged
    held_since: float | None = None
    blocked_until: float | None = None  # valve limit: no step up before this
    limit_at: float | None = None  # the floor water when the valve limit was judged
    loops: tuple[int, ...] = ()  # the loops open at the last pass
    steps: tuple[Step, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["steps"] = [asdict(s) for s in self.steps]
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any] | None) -> AdState:
        if not isinstance(d, dict):
            return cls()
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__ and k != "steps"}
        if isinstance(known.get("loops"), list):
            known["loops"] = tuple(known["loops"])
        steps = tuple(Step(**s) for s in d.get("steps") or [] if isinstance(s, dict) and set(s) == {"t", "flow", "kind", "why"})
        try:
            return cls(**known, steps=steps)
        except TypeError:
            return cls()


def _g(v: float) -> str:
    return f"{v:g}"


def _log(st: AdState, now: float, kind: str, why: str) -> tuple[Step, ...]:
    return (st.steps + (Step(now, st.flow if st.flow is not None else 0, kind, why),))[-KEEP_STEPS:]


def clamp(v: float, a: Adaptive) -> float:
    return min(max(v, a.low), a.high)


def opened(st: AdState, a: Adaptive, now: float, why: str, loops: tuple[int, ...] = ()) -> AdState:
    """The first loop opened: start at the starting point."""
    st = replace(st, flow=clamp(a.start, a), phase="settling", last_check=now, calm_from=now + SETTLE_S,
                 sum=0.0, secs=0.0, before=None, stepped=None, held_since=None, blocked_until=None,
                 limit_at=None, loops=tuple(loops))
    return replace(st, steps=_log(st, now, "start", why))


def closed(st: AdState) -> AdState:
    """Every loop closed: nothing is asked; the next opening starts again."""
    return replace(st, flow=None, phase="idle", last_check=None, sum=0.0, secs=0.0, stepped=None, held_since=None,
                   blocked_until=None, limit_at=None, loops=())


def loops_changed(st: AdState, now: float, loops: tuple[int, ...], why: str = "The open loops changed") -> AdState:
    """Loops opened or closed while others stayed open: the floor needs a different amount of heat.

    A step still being judged is not judged (the change, not the boiler, moved the floor water),
    a valve limit judged before is forgotten, and the next few minutes of mixing are not counted.
    The window itself carries on, so loops that come and go often never stall the checks.
    """
    limited = st.phase == "valve_limit"
    st = replace(st, loops=tuple(loops), calm_from=max(st.calm_from, now + SETTLE_S),
                 stepped=None if st.stepped == "up" else st.stepped, before=None,
                 blocked_until=None, limit_at=None)
    if limited:
        st = replace(st, phase="changed")
        st = replace(st, steps=_log(st, now, "changed", f"{why}: the valve limit no longer applies"))
    return st


def count(st: AdState, supply: float | None, counting: bool, t0: float, t1: float) -> AdState:
    """Add the floor water between t0 and t1 to the window, when it counts."""
    lo = max(t0, st.calm_from)
    if not counting or supply is None or t1 <= lo:
        return st
    return replace(st, sum=st.sum + supply * (t1 - lo), secs=st.secs + (t1 - lo))


def _changed(st: AdState, now: float, flow: float, **kw) -> AdState:
    return replace(st, flow=flow, calm_from=now + SETTLE_S, **kw)


def check(st: AdState, a: Adaptive, now: float) -> AdState:
    """Every check_s: apply the rules to the floor water averaged since the last check."""
    if st.flow is None or st.last_check is None or now - st.last_check < a.check_s:
        return st
    if st.secs < a.check_s * MIN_SHARE:
        # Too little counted (loops shut, pump off, settling): wait for a fuller window.
        return st
    avg = round(st.sum / st.secs, 2)
    lo, hi = round(a.want - a.close, 2), round(a.want + a.close, 2)
    st = replace(st, last_check=now, sum=0.0, secs=0.0, last=avg)
    flow = st.flow
    w = f"Floor water {avg:.1f} °C"

    if avg < lo:
        if st.stepped == "up" and st.before is not None and avg - st.before < a.gain:
            back = clamp(flow - a.step, a)
            st = _changed(st, now, back, phase="valve_limit", stepped=None, held_since=None,
                          blocked_until=now + LIMIT_CHECKS * a.check_s, limit_at=avg)
            return replace(st, steps=_log(st, now, "limit",
                f"The step to {_g(flow)} °C warmed the floor water by only {avg - st.before:.1f} °C: "
                f"the mixing valve is the limit · back to {_g(back)} °C"))
        if st.stepped == "down":
            up = clamp(flow + a.step, a)
            st = _changed(st, now, up, phase="holding", stepped=None, held_since=now, before=None)
            return replace(st, steps=_log(st, now, "back",
                f"{w}, below {_g(lo)}: {_g(flow)} was too little · back to {_g(up)}, holding {_dur(a.lower_s)}"))
        note = ""
        if st.blocked_until is not None and now < st.blocked_until:
            if st.limit_at is None or avg >= st.limit_at - a.close:
                return replace(st, phase="valve_limit")
            # The floor water fell well below where the valve held it: the valve is not what holds it now.
            note = f" · well below the {st.limit_at:.1f} °C the valve held, so the valve is not the limit now"
        if flow >= a.high:
            if st.phase != "ceiling":
                st = replace(st, phase="ceiling", stepped=None)
                return replace(st, steps=_log(st, now, "ceiling",
                    f"{w}, below {_g(lo)}, but {_g(flow)} °C is the most it may ask"))
            return st
        up = min(flow + a.step, a.high)
        st = _changed(st, now, up, phase="rising", stepped="up", before=avg, held_since=None, blocked_until=None,
                      limit_at=None)
        return replace(st, steps=_log(st, now, "up", f"{w}, below {_g(lo)}{note}"))

    if avg > hi:
        if flow <= a.low:
            if st.phase != "lowest":
                st = replace(st, phase="lowest", stepped=None)
                return replace(st, steps=_log(st, now, "lowest",
                    f"{w}, above {_g(hi)}, but {_g(flow)} °C is the least it may ask"))
            return st
        down = max(flow - a.step, a.low)
        st = _changed(st, now, down, phase="holding", stepped=None, held_since=None, before=None)
        return replace(st, steps=_log(st, now, "down", f"{w}, above {_g(hi)}"))

    # Inside the band.
    st = replace(st, stepped=None if st.stepped == "up" else st.stepped, blocked_until=None, limit_at=None)
    if st.held_since is None or st.phase not in ("holding",):
        st = replace(st, phase="holding", held_since=now if st.held_since is None else st.held_since)
        st = replace(st, steps=_log(st, now, "hold", f"{w}, within {_g(lo)}–{_g(hi)}"))
    if now - st.held_since >= a.lower_s and flow > a.low:
        down = max(flow - a.step, a.low)
        st = _changed(st, now, down, phase="lower", stepped="down", held_since=None, before=None)
        return replace(st, steps=_log(st, now, "down", f"Held {_dur(a.lower_s)} at {_g(flow)} · trying lower"))
    if st.stepped == "down":
        st = replace(st, stepped=None)  # the lower value held: keep it
    return st


def settings_changed(st: AdState, a: Adaptive) -> AdState:
    """New limits: keep the asked value inside them."""
    if st.flow is None:
        return st
    return replace(st, flow=clamp(st.flow, a))


def next_at(st: AdState, a: Adaptive) -> float | None:
    return None if st.last_check is None else st.last_check + a.check_s


def _dur(s: float) -> str:
    m = round(s / 60)
    return f"{m // 60:g} h" if m >= 60 and m % 60 == 0 else f"{m} min"
