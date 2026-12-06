"""What decides a loop, in one ordered pass.

guard cut-off > frost > manual / hold > surface limit > season > window pause >
room logic. The minimum open and closed times hold back only the window pause and
room logic, and never a change the owner just made (a new setting, or a loop set back to
Auto): that applies at once. Each verdict carries the checks in the order they ran, so the
page can show which one decided. Pure: the coordinator passes `now` and every reading.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Literal

from .const import SURFACE_HYST
from .model import Config
from .valves import relay_means_open

Rule = Literal["guard", "frost", "manual", "hold", "surface", "season", "window", "room", "keep"]


@dataclass(frozen=True)
class Demand:
    room: str
    demand: bool
    temperature: float | None
    target: float | None
    window_open: bool
    frost: bool
    at: float
    window_since: float | None = None  # set by the coordinator when window_open turns true


@dataclass(frozen=True)
class LoopState:
    open: bool
    changed_at: float
    mode: Literal["manual", "auto"]
    hold: bool | None  # manual: the state set by hand; auto: None, or the held state
    surface_closed: bool = False


@dataclass(frozen=True)
class Guard:
    state: Literal["ok", "warn", "cut"]
    under_warn_since: float | None


@dataclass(frozen=True)
class Inputs:
    now: float
    supply: float | None
    heating_season: bool
    rt_linked: bool
    demands: dict[str, Demand]
    surface: dict[str, float | None]
    room_wants: dict[int, bool | None]
    room_reasons: dict[int, str] = field(default_factory=dict)
    windows: dict[str, float] = field(default_factory=dict)  # room → open since, from its window sensor
    # With areas: each loop's floor surfaces, (area name, reading, limit), in place of its rooms' floor sensors.
    loop_surface: dict[int, list[tuple[str, float | None, float]]] | None = None
    # The owner's own change in this pass ("you set Most loops open at once to 2"): it skips the
    # minimum times for the loops it moves — those whose room logic changed since the last pass,
    # and those named in user_loops (set back to Auto).
    user_change: str | None = None
    user_loops: frozenset[int] = frozenset()
    prev_room_wants: dict[int, bool | None] = field(default_factory=dict)
    clock: Callable[[float], str] = field(default=lambda t: time.strftime("%H:%M", time.localtime(t)))


CheckState = Literal["pass", "says", "decides", "skipped"]


@dataclass(frozen=True)
class Check:
    key: str  # guard | frost | hand | surface | season | window | room | minimum
    label: str
    state: CheckState
    text: str


@dataclass(frozen=True)
class Verdict:
    open: bool
    reason: str
    rule: Rule
    surface_closed: bool = False
    checks: tuple[Check, ...] = ()
    until: float | None = None  # held by a minimum time until then
    skipped: bool = False  # a minimum time was skipped for the owner's own change


def _mins(sec: float) -> str:
    return f"{round(sec / 60)} min"


def next_guard(g: Guard, supply: float | None, warn: float, cut: float, now: float, recover_s: float) -> Guard:
    if supply is None:
        # No reading: keep what we had. A cut-off never lifts on an unknown.
        return Guard(g.state, None) if g.state == "cut" else g
    if supply > cut:
        return Guard("cut", None)
    if g.state == "cut":
        if supply >= warn:
            return Guard("cut", None)
        since = g.under_warn_since if g.under_warn_since is not None else now
        return Guard("ok", None) if now - since >= recover_s else Guard("cut", since)
    return Guard("warn" if supply > warn else "ok", None)


def controllable(n: int, cfg: Config, inputs: Inputs, heard: set[str]) -> bool:
    """Room Thermostat controls a loop once linked, mapped, and one of its rooms has spoken."""
    rooms = cfg.loops[n].rooms
    return inputs.rt_linked and bool(rooms) and any(r in heard for r in rooms)


def _surface(cfg: Config, n: int, prev: bool, surface: dict[str, float | None],
             per_loop: dict[int, list[tuple[str, float | None, float]]] | None = None) -> tuple[bool, str]:
    if per_loop is not None:
        floors = per_loop.get(n, [])
    else:
        floors = []
        for room_id in cfg.loops[n].rooms:
            room = cfg.rooms.get(room_id)
            if room is not None and room.floor_sensor:
                floors.append((room.name, surface.get(room_id), room.surface_max))
    closed, why = prev, ""
    for name, reading, limit in floors:
        if reading is None:
            continue
        if reading >= limit:
            return True, f"{name} floor {reading:.1f} °C, at its {limit:g} °C limit"
        if reading <= limit - SURFACE_HYST:
            closed = False
        elif prev:
            why = f"{name} floor {reading:.1f} °C, reopens at {limit - SURFACE_HYST:g} °C"
    return closed, why


def decide(cfg: Config, states: dict[int, LoopState], guard: Guard, inputs: Inputs,
           controllable: dict[int, bool]) -> dict[int, Verdict]:
    s = cfg.settings
    now = inputs.now
    hhmm = inputs.clock
    out: dict[int, Verdict] = {}
    for n, loop in cfg.loops.items():
        st = states[n]
        demands = [inputs.demands[r] for r in loop.rooms if r in inputs.demands]
        if s.surface_limit:
            surface_closed, surface_why = _surface(cfg, n, st.surface_closed, inputs.surface, inputs.loop_surface)
        else:
            surface_closed, surface_why = False, ""
        checks: list[Check] = []

        def check(key: str, label: str, state: CheckState, text: str) -> None:
            checks.append(Check(key, label, state, text))

        def verdict(open_: bool, reason: str, rule: Rule, **kw) -> Verdict:
            return Verdict(open_, reason, rule, surface_closed, tuple(checks), **kw)

        def decided(key: str, label: str, open_: bool, reason: str, rule: Rule) -> Verdict:
            check(key, label, "decides", reason)
            return verdict(open_, reason, rule)

        if guard.state == "cut":
            out[n] = decided("guard", "Supply guard", False, f"Supply above {s.guard_cut:g} °C: every loop closed", "guard")
            continue
        if inputs.supply is None:
            check("guard", "Supply guard", "says", "No supply reading")
        elif guard.state == "warn":
            check("guard", "Supply guard", "says",
                  f"Supply {inputs.supply:.1f} °C, above the {s.guard_warn:g} °C warning · every loop closes at {s.guard_cut:g} °C")
        else:
            check("guard", "Supply guard", "pass", f"Supply {inputs.supply:.1f} °C, under the {s.guard_warn:g} °C warning")
        frost = next((d for d in demands if d.frost), None)
        if frost is not None:
            name = cfg.rooms[frost.room].name if frost.room in cfg.rooms else frost.room
            out[n] = decided("frost", "Frost protection", True, f"{name} in frost protection", "frost")
            continue
        if not controllable.get(n, False):
            want = st.hold if st.hold is not None else st.open
            out[n] = decided("hand", "By hand", want, "Set by hand on this page", "manual")
            continue
        if st.hold is not None:
            out[n] = decided("hand", "Held by hand", st.hold, "Held by hand · set Auto to give control back", "hold")
            continue
        check("hand", "Held by hand", "pass", "No, on Auto")
        if surface_closed:
            out[n] = decided("surface", "Floor surface", False, surface_why, "surface")
            continue
        if s.surface_limit:
            check("surface", "Floor surface", "pass", surface_why or "Under its limit")
        if not inputs.heating_season:
            out[n] = decided("season", "Heating season", relay_means_open(False, loop.valve_type),
                             "Out of the heating season: valve at rest", "season")
            continue
        check("season", "Heating season", "pass", "In the heating season")

        since = [d.window_since for d in demands if d.window_open and d.window_since is not None]
        since += [inputs.windows[r] for r in loop.rooms if r in inputs.windows]
        first = min(since) if since and s.window_pause else None
        if first is not None and now - first >= s.window_delay_s:
            want, reason, rule = False, f"Window open {int((now - first) // 60)} min · paused until it closes", "window"
            check("window", "Window", "says", reason)
        else:
            check("window", "Window", "pass",
                  "Window pause is off" if not s.window_pause
                  else f"Window open {int((now - first) // 60)} min · pauses after {_mins(s.window_delay_s)}"
                  if first is not None else "No window open")
            wanted = inputs.room_wants.get(n)
            if wanted is None:
                out[n] = decided("room", "Room", st.open, "No room logic yet", "keep")
                continue
            want, reason, rule = wanted, inputs.room_reasons.get(n, ""), "room"
            check("room", "Room", "says", f"Wants it {'open' if want else 'closed'}. {reason}".strip())

        if want != st.open:
            age = now - st.changed_at
            hold = s.min_open_s if st.open else s.min_closed_s
            if age < hold:
                until = st.changed_at + hold
                word, did = ("open", "opened") if st.open else ("closed", "closed")
                setting = f"A loop stays {word} at least {_mins(hold)}"
                mine = rule == "room" and inputs.user_change is not None and (
                    n in inputs.user_loops or inputs.prev_room_wants.get(n, want) != want)
                if mine:
                    checks[-1] = replace(checks[-1], state="decides")
                    check("minimum", "Minimum times", "skipped",
                          f"{word.capitalize()} until {hhmm(until)} · skipped: {inputs.user_change}")
                    out[n] = verdict(want, f"{reason} · applied now: {inputs.user_change}", rule, skipped=True)
                    continue
                check("minimum", "Minimum times", "decides",
                      f"Holds it {word} until {hhmm(until)}. It {did} at {hhmm(st.changed_at)}. "
                      f"{setting} (Settings › Minimum times).")
                out[n] = verdict(st.open, f"Waiting until {hhmm(until)} · {setting} ({did} at {hhmm(st.changed_at)})",
                                 rule, until=until)
                continue
        checks[-1] = replace(checks[-1], state="decides")
        out[n] = verdict(want, reason, rule)
    return out
