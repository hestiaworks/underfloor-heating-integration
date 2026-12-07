"""Problems, in plain words. Each key is also a problem binary sensor, so keys are permanent. Pure."""

from __future__ import annotations

from dataclasses import dataclass

from .const import UNKNOWN_PROBLEM_S
from .decide import Guard, LoopState, Verdict
from .model import Config, calibrated

PROBLEM_KEYS = ("supply_cutoff", "supply_high", "supply_sensor", "valve_unknown", "pump_power_on",
                "manual_hold", "manual_loops", "window_pause", "standby_loop", "calibration", "setup_override")
_ORDER = {"critical": 0, "warning": 1, "info": 2}
STANDBY_S = 7 * 86400


@dataclass(frozen=True)
class Problem:
    key: str
    severity: str
    title: str
    detail: str
    action: str | None = None


def _names(cfg: Config, ns: list[int]) -> str:
    names = [cfg.loops[n].name for n in ns]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def evaluate(now: float, cfg: Config, supply: float | None, guard: Guard, valves: dict[int, str],
             unknown_since: dict[int, float | None], verdicts: dict[int, Verdict], states: dict[int, LoopState],
             controllable: dict[int, bool], rt_linked: bool, plug_power_on: str | None,
             last_opened: dict[int, float | None], setup_override: bool = False) -> list[Problem]:
    s = cfg.settings
    out: list[Problem] = []
    if guard.state == "cut":
        reading = f"{supply:.1f} °C" if supply is not None else "above the cut-off"
        out.append(Problem("supply_cutoff", "critical", f"Manifold supply {reading} · every loop closed",
                           f"Above the {s.guard_cut:g} °C cut-off. The mixing valve is probably stuck open. "
                           f"Loops reopen once supply stays under {s.guard_warn:g} °C for 10 min."))
    elif guard.state == "warn" and supply is not None:
        out.append(Problem("supply_high", "warning", f"Manifold supply {supply:.1f} °C",
                           f"Above the {s.guard_warn:g} °C warning (mixing valve {s.mixing:g} + {s.guard_warn - s.mixing:g}). "
                           f"Check the mixing valve. Every loop closes at {s.guard_cut:g} °C."))
    if supply is None:
        out.append(Problem("supply_sensor", "warning", "Supply temperature not available",
                           "The supply guard cannot act without it. Loops keep their state. Check the valve board."))

    stuck = [n for n, v in valves.items() if v == "unknown"
             and unknown_since.get(n) is not None and now - unknown_since[n] >= UNKNOWN_PROBLEM_S]
    if stuck:
        minutes = int((now - min(unknown_since[n] for n in stuck)) // 60)
        out.append(Problem("valve_unknown", "warning", f"{_names(cfg, stuck)} — valve state unknown for {minutes} min",
                           "The valve board hasn't reported. It keeps the last position; "
                           "the wanted state is sent again every minute."))
    if s.pump_plug and plug_power_on is not None and plug_power_on != "on":
        out.append(Problem("pump_power_on", "warning", "The pump plug stays off after a power cut",
                           "If Home Assistant does not come back, valves that are open get no circulation "
                           "and the floor goes cold. Set the plug to come back on.", "Set to on"))

    held = [n for n, st in states.items() if st.mode == "auto" and st.hold is not None and controllable.get(n)]
    if held:
        out.append(Problem("manual_hold", "info", f"{_names(cfg, held)} held by hand",
                           "Room Thermostat no longer opens or closes it. "
                           "Set it back to Auto on the loop when you are done.", "Set all to Auto"))
    manual = [n for n in cfg.loops if not controllable.get(n)]
    if manual:
        if not rt_linked:
            detail = "Room Thermostat is not linked, so loops open and close only when you set them on this page."
        else:
            detail = (f"{_names(cfg, manual)} {'is' if len(manual) == 1 else 'are'} not controlled by a room yet: "
                      "not mapped, or waiting for Room Thermostat to send that room's demand.")
        out.append(Problem("manual_loops", "info", f"{len(manual)} of {len(cfg.loops)} loops set by hand", detail))
    for n, v in verdicts.items():
        if v.rule == "window":
            minutes = v.reason.split("Window open ")[1].split(" min")[0] if "Window open " in v.reason else "?"
            out.append(Problem("window_pause", "info", f"{cfg.loops[n].name} paused · window open {minutes} min",
                               "Resumes when the window closes. Frost protection still applies."))
            break
    for room in cfg.rooms.values():
        order = [m for m in room.order if m in cfg.loops and not cfg.loops[m].always_open]
        if len(order) < 2:
            continue
        for n in order[room.most_open:]:
            last = last_opened.get(n)
            if controllable.get(n) and (last is None or now - last > STANDBY_S):
                out.append(Problem("standby_loop", "info", f"{cfg.loops[n].name} has not opened for 7 days",
                                   f"It stands by in the {room.name} order. "
                                   "Turn on daily rotation if that part of the floor feels cold."))
                break
    if setup_override:
        out.append(Problem("setup_override", "info", "Setup is holding the loops",
                           "Calibrate flow has loops open or closed for Setup. They go back when "
                           "Setup is left, or on their own 30 min after its last step. Frost protection still applies."))
    if not s.flow_one:
        out.append(Problem("calibration", "info", "Flow not calibrated yet",
                           "Heat figures need the rotameter readings. Run Calibrate flow."))
    elif not calibrated(s):
        out.append(Problem("calibration", "info", f"No flow reading at pump speed {s.pump_speed}",
                           "Calibrate flow again, or set the speed the pump is really on in Settings → Manifold."))
    return sorted(out, key=lambda p: _ORDER[p.severity])
