"""How warm the floor asks the boiler to be: Adaptive, watching the floor water.

Pure: no Home Assistant. The floor water (the manifold supply, after the mixing valve) is
averaged between checks, counting only while a loop is open, the pump runs and the boiler is
not making hot water for the taps, after a short settling time. The rules, the same sentences
the Settings page shows:

- When the first loop opens, or the number of open loops changes, ask the value remembered for
  that many open loops (else the starting point).
- Floor water below the band: one step up each check, up to the most it may ask. Still below
  an hour at the most: say so (turn the mixing-valve knob up).
- Inside the band: keep the value, and remember it for this many open loops.
- Above the band at `down_checks` checks in a row: one step down, never below the least.

See the hub design 2026-12-07-reliable-floor-heat-design.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from typing import Any

SETTLE_S = 300  # after the asked value changes, a loop opens, or hot water for the taps ends
MIN_SHARE = 0.5  # a check needs at least half of its time counted, or it waits
KEEP_STEPS = 40
KNOB_S = 3600  # at the most it may ask and still below the band this long: turn the knob up
PHASES = ("idle", "settling", "rising", "holding", "ceiling", "knob", "lowest")


@dataclass(frozen=True)
class Adaptive:
    want: float
    close: float
    start: float
    low: float
    high: float
    step: float
    check_s: float
    down_checks: int = 2


@dataclass(frozen=True)
class Step:
    t: float
    flow: float
    kind: str  # start | remembered | up | down | hold | ceiling | knob | lowest
    why: str


@dataclass(frozen=True)
class AdState:
    flow: float | None = None  # what is asked; None until the first loop opens
    phase: str = "idle"  # see PHASES
    last_check: float | None = None  # the window runs from here
    calm_from: float = 0.0  # time before this does not count
    sum: float = 0.0  # supply × seconds counted in this window
    secs: float = 0.0
    last: float | None = None  # the floor water at the last check
    above: int = 0  # checks above the band in a row
    short_since: float | None = None  # first check below the band at the most it may ask
    memory: dict[str, float] = field(default_factory=dict)  # number of open loops → a value that held
    memory_want: float | None = None  # the floor water wanted when those values held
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
        mem = known.get("memory")
        known["memory"] = ({str(k): float(v) for k, v in mem.items()
                            if isinstance(v, (int, float)) and not isinstance(v, bool)}
                           if isinstance(mem, dict) else {})
        if known.get("phase") not in PHASES:
            # A phase from before 0.7.0 (valve_limit, lower, changed): carry on holding.
            known["phase"] = "holding" if known.get("flow") is not None else "idle"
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


def _key(loops: tuple[int, ...] | list[int]) -> str:
    return str(len(loops))


def start_for(st: AdState, a: Adaptive, loops: tuple[int, ...] | list[int]) -> tuple[float, bool]:
    """Where to start for this many open loops: (value, True) when it is a remembered one."""
    mem = st.memory.get(_key(loops))
    return (clamp(mem, a), True) if mem is not None else (clamp(a.start, a), False)


def opened(st: AdState, a: Adaptive, now: float, why: str, loops: tuple[int, ...] = ()) -> AdState:
    """The first loop opened: the value remembered for this many open loops, else the starting point."""
    flow, remembered = start_for(st, a, loops)
    st = replace(st, flow=flow, phase="settling", last_check=now, calm_from=now + SETTLE_S,
                 sum=0.0, secs=0.0, above=0, short_since=None, loops=tuple(loops))
    return replace(st, steps=_log(st, now, "remembered" if remembered else "start", why))


def closed(st: AdState) -> AdState:
    """Every loop closed: nothing is asked. The remembered values stay for the next opening."""
    return replace(st, flow=None, phase="idle", last_check=None, sum=0.0, secs=0.0, above=0, short_since=None,
                   loops=())


def loops_changed(st: AdState, a: Adaptive, now: float, loops: tuple[int, ...],
                  why: str = "The open loops changed") -> AdState:
    """Loops opened or closed while others stayed open: the floor needs a different amount of heat.

    A value remembered for the new number of open loops is asked at once. A new number of open
    loops starts a fresh window: what was counted before belongs to the old number (and maybe the
    old value), so it must neither judge the new value nor be remembered for the new number. A swap
    of loops at the same number keeps the window, so loops that come and go never stall it. The
    next few minutes of mixing are not counted either way.
    """
    count_changed = len(loops) != len(st.loops)
    st = replace(st, loops=tuple(loops), calm_from=max(st.calm_from, now + SETTLE_S), above=0, short_since=None)
    if count_changed:
        st = replace(st, sum=0.0, secs=0.0, last_check=now if st.last_check is not None else None)
    mem = st.memory.get(_key(loops)) if count_changed else None
    if mem is None or st.flow is None or clamp(mem, a) == st.flow:
        return st
    st = replace(st, flow=clamp(mem, a), phase="settling")
    return replace(st, steps=_log(st, now, "remembered",
                                  f"{why}: {len(loops)} open, back to {_g(st.flow)} °C, which held before"))


def hot_water_ended(st: AdState, now: float) -> AdState:
    """The boiler went back from hot water for the taps: the floor water settles first."""
    return replace(st, calm_from=max(st.calm_from, now + SETTLE_S))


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
        # Too little counted (loops shut, pump off, settling, hot water): wait for a fuller window.
        return st
    avg = round(st.sum / st.secs, 2)
    lo, hi = round(a.want - a.close, 2), round(a.want + a.close, 2)
    st = replace(st, last_check=now, sum=0.0, secs=0.0, last=avg)
    flow = st.flow
    w = f"Floor water {avg:.1f} °C"

    if avg < lo:
        st = replace(st, above=0)
        if flow >= a.high:
            since = st.short_since if st.short_since is not None else now
            st = replace(st, short_since=since)
            if now - since >= KNOB_S:
                if st.phase != "knob":
                    st = replace(st, phase="knob")
                    return replace(st, steps=_log(st, now, "knob",
                        f"{w}, below {_g(lo)} for an hour at {_g(flow)} °C, the most it may ask: "
                        f"turn the mixing-valve knob up a little"))
                return st
            if st.phase not in ("ceiling", "knob"):
                st = replace(st, phase="ceiling")
                return replace(st, steps=_log(st, now, "ceiling",
                    f"{w}, below {_g(lo)}, but {_g(flow)} °C is the most it may ask"))
            return st
        up = min(flow + a.step, a.high)
        st = _changed(st, now, up, phase="rising", short_since=None)
        return replace(st, steps=_log(st, now, "up", f"{w}, below {_g(lo)}"))

    st = replace(st, short_since=None)
    if avg > hi:
        if st.phase in ("knob", "ceiling"):
            st = replace(st, phase="holding")  # no longer short: the warning goes
        above = st.above + 1
        if above < a.down_checks:
            return replace(st, above=above)
        st = replace(st, above=0)
        if flow <= a.low:
            if st.phase != "lowest":
                st = replace(st, phase="lowest")
                return replace(st, steps=_log(st, now, "lowest",
                    f"{w}, above {_g(hi)}, but {_g(flow)} °C is the least it may ask"))
            return st
        down = max(flow - a.step, a.low)
        st = _changed(st, now, down, phase="holding")
        checks = f" at {a.down_checks} checks in a row" if a.down_checks > 1 else ""
        return replace(st, steps=_log(st, now, "down", f"{w}, above {_g(hi)}{checks}"))

    # Inside the band: keep it, and remember it for this many open loops.
    st = replace(st, above=0, memory={**st.memory, _key(st.loops): flow}, memory_want=a.want)
    if st.phase != "holding":
        st = replace(st, phase="holding")
        st = replace(st, steps=_log(st, now, "hold", f"{w}, within {_g(lo)}–{_g(hi)}"))
    return st


def settings_changed(st: AdState, a: Adaptive) -> AdState:
    """New limits: keep the asked value inside them. A new floor water wanted makes the
    remembered values wrong: they are forgotten."""
    if st.memory_want is not None and st.memory_want != a.want:
        st = replace(st, memory={}, memory_want=None)
    if st.flow is None:
        return st
    return replace(st, flow=clamp(st.flow, a))


def next_at(st: AdState, a: Adaptive) -> float | None:
    return None if st.last_check is None else st.last_check + a.check_s
