"""What decides a loop, in one ordered pass.

guard cut-off > frost > manual / hold > surface limit > season > window pause >
room logic. The minimum open and closed times hold back only the window pause and
room logic. Pure: the coordinator passes `now` and every reading.
"""

from __future__ import annotations

from dataclasses import dataclass, field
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


@dataclass(frozen=True)
class Verdict:
    open: bool
    reason: str
    rule: Rule
    surface_closed: bool = False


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
    out: dict[int, Verdict] = {}
    for n, loop in cfg.loops.items():
        st = states[n]
        demands = [inputs.demands[r] for r in loop.rooms if r in inputs.demands]
        if s.surface_limit:
            surface_closed, surface_why = _surface(cfg, n, st.surface_closed, inputs.surface, inputs.loop_surface)
        else:
            surface_closed, surface_why = False, ""

        def verdict(open_: bool, reason: str, rule: Rule) -> Verdict:
            return Verdict(open_, reason, rule, surface_closed)

        if guard.state == "cut":
            out[n] = verdict(False, f"Supply above {s.guard_cut:g} °C: every loop closed", "guard")
            continue
        frost = next((d for d in demands if d.frost), None)
        if frost is not None:
            out[n] = verdict(True, f"{cfg.rooms[frost.room].name if frost.room in cfg.rooms else frost.room} in frost protection", "frost")
            continue
        if not controllable.get(n, False):
            want = st.hold if st.hold is not None else st.open
            out[n] = verdict(want, "Set by hand on this page", "manual")
            continue
        if st.hold is not None:
            out[n] = verdict(st.hold, "Held by hand · set Auto to give control back", "hold")
            continue
        if surface_closed:
            out[n] = verdict(False, surface_why, "surface")
            continue
        if not inputs.heating_season:
            out[n] = verdict(relay_means_open(False, loop.valve_type), "Out of the heating season: valve at rest", "season")
            continue

        since = [d.window_since for d in demands if d.window_open and d.window_since is not None]
        since += [inputs.windows[r] for r in loop.rooms if r in inputs.windows]
        first = min(since) if since and s.window_pause else None
        if first is not None and now - first >= s.window_delay_s:
            want, reason, rule = False, f"Window open {int((now - first) // 60)} min · paused until it closes", "window"
        else:
            wanted = inputs.room_wants.get(n)
            if wanted is None:
                out[n] = verdict(st.open, "No room logic yet", "keep")
                continue
            want, reason, rule = wanted, inputs.room_reasons.get(n, ""), "room"

        if want != st.open:
            age = now - st.changed_at
            if st.open and age < s.min_open_s:
                left = int((s.min_open_s - age) // 60) + 1
                want, reason = True, f"Minimum open time · can close in {left} min"
            elif not st.open and age < s.min_closed_s:
                left = int((s.min_closed_s - age) // 60) + 1
                want, reason = False, f"Minimum closed time · can reopen in {left} min"
        out[n] = verdict(want, reason, rule)
    return out
