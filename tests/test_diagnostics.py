"""Problems: each is also a problem binary sensor, with the canvas wording."""

from dataclasses import replace

from custom_components.underfloor_heating.decide import Guard, LoopState, Verdict
from custom_components.underfloor_heating.diagnostics import PROBLEM_KEYS, evaluate
from custom_components.underfloor_heating.model import Room, default_config

T = 1_000_000.0
DAY = 86400


def cfg():
    c = default_config()
    loops = dict(c.loops)
    for n in (1, 2, 3, 4):
        loops[n] = replace(loops[n], rooms=["living_room"], name=["North", "Centre", "South", "East"][n - 1])
    rooms = {"living_room": Room("living_room", "Living room", "rt", order=[2, 1, 3, 4], most_open=2)}
    return replace(c, loops=loops, rooms=rooms)


def run(**kw):
    base = dict(now=T, cfg=cfg(), supply=38.0, guard=Guard("ok", None),
                valves={n: "closed" for n in range(1, 7)}, unknown_since={},
                verdicts={n: Verdict(False, "", "room") for n in range(1, 7)},
                states={n: LoopState(False, T - DAY, "auto", None) for n in range(1, 7)},
                controllable={n: n <= 4 for n in range(1, 7)}, rt_linked=True,
                plug_power_on=None, last_opened={n: T - 3600 for n in range(1, 7)})
    base.update(kw)
    return evaluate(**base)


def keys(problems):
    return [p.key for p in problems]


def test_all_quiet():
    assert keys(run(controllable={n: True for n in range(1, 7)}, cfg=replace(cfg(), settings=replace(cfg().settings, flow_one={"2": 1.9})))) == []


def test_supply_cutoff_is_critical_and_first():
    p = run(supply=48.6, guard=Guard("cut", None))
    assert p[0].key == "supply_cutoff" and p[0].severity == "critical"
    assert p[0].title == "Manifold supply 48.6 °C · every loop closed"
    assert "Loops reopen once supply stays under 43 °C for 10 min" in p[0].detail


def test_supply_high_warning():
    p = [x for x in run(supply=44.1, guard=Guard("warn", None)) if x.key == "supply_high"][0]
    assert p.severity == "warning" and "43 °C warning (mixing valve 38 + 5)" in p.detail


def test_supply_sensor_missing():
    assert "supply_sensor" in keys(run(supply=None))


def test_valve_unknown_after_five_minutes():
    v = {**{n: "closed" for n in range(1, 7)}, 2: "unknown"}
    assert "valve_unknown" not in keys(run(valves=v, unknown_since={2: T - 299}))
    p = [x for x in run(valves=v, unknown_since={2: T - 360}) if x.key == "valve_unknown"][0]
    assert p.title == "Centre — valve state unknown for 6 min"


def test_pump_power_on_warning():
    c = replace(cfg(), settings=replace(cfg().settings, pump_plug="switch.manifold_pump_plug"))
    p = [x for x in run(cfg=c, plug_power_on="off") if x.key == "pump_power_on"][0]
    assert p.severity == "warning" and p.action == "Set to on"
    assert "pump_power_on" not in keys(run(cfg=c, plug_power_on="on"))


def test_manual_hold_info():
    st = {n: LoopState(True, T, "auto", True if n == 2 else None) for n in range(1, 7)}
    p = [x for x in run(states=st) if x.key == "manual_hold"][0]
    assert p.severity == "info" and "Centre" in p.title and p.action == "Set all to Auto"


def test_manual_loops_when_unlinked():
    p = [x for x in run(rt_linked=False, controllable={n: False for n in range(1, 7)}) if x.key == "manual_loops"][0]
    assert p.detail.startswith("Room Thermostat is not linked")


def test_window_pause():
    vs = {n: Verdict(False, "", "room") for n in range(1, 7)}
    vs[1] = Verdict(False, "Window open 18 min · paused until it closes", "window")
    p = [x for x in run(verdicts=vs) if x.key == "window_pause"][0]
    assert p.title == "North paused · window open 18 min"


def test_standby_loop_after_seven_days():
    lo = {n: T - 3600 for n in range(1, 7)}
    lo[4] = T - 7 * DAY - 1
    p = [x for x in run(last_opened=lo) if x.key == "standby_loop"][0]
    assert "East" in p.title and "rotation" in p.detail


def test_calibration():
    assert "calibration" in keys(run())
    c = replace(cfg(), settings=replace(cfg().settings, pump_speed=3, flow_one={"2": 1.9}))
    p = [x for x in run(cfg=c) if x.key == "calibration"][0]
    assert "speed 3" in p.title


def test_keys_are_known():
    assert set(PROBLEM_KEYS) == {"supply_cutoff", "supply_high", "supply_sensor", "valve_unknown", "pump_power_on",
                                 "manual_hold", "manual_loops", "window_pause", "standby_loop", "calibration", "setup_override"}


def test_pump_previous_is_not_safe():
    c = replace(cfg(), settings=replace(cfg().settings, pump_plug="switch.manifold_pump_plug"))
    assert "pump_power_on" in keys(run(cfg=c, plug_power_on="previous"))


def test_an_always_open_loop_takes_no_place_in_the_standby_order():
    """Order 2 → 1 → 3 → 4, two at once, 2 always open: 1 and 3 lead, only 4 stands by."""
    c = cfg()
    c = replace(c, loops={**c.loops, 2: replace(c.loops[2], always_open=True)})
    lo = {n: T - 3600 for n in range(1, 7)}
    lo[3] = T - 7 * DAY - 1
    assert "standby_loop" not in keys(run(cfg=c, last_opened=lo))
