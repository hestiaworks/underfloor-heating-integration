"""What decides a loop: guard, frost, manual, hold, surface, window, room, season."""

from dataclasses import replace

from custom_components.underfloor_heating.decide import (
    Demand, Guard, Inputs, LoopState, controllable, decide, next_guard,
)
from custom_components.underfloor_heating.model import Room, default_config

T = 1_000_000.0
H = 3600


def cfg():
    c = default_config()
    loops = dict(c.loops)
    loops[1] = replace(loops[1], rooms=["living_room"])
    loops[6] = replace(loops[6], rooms=["bathroom"])
    rooms = {
        "living_room": Room("living_room", "Living room", "rt", order=[1]),
        "bathroom": Room("bathroom", "Bathroom", "rt", floor_sensor="sensor.bath_floor", surface_max=29, order=[6]),
    }
    return replace(c, loops=loops, rooms=rooms)


def states(open_=True, changed=T - 10 * H, mode="auto", hold=None):
    return {n: LoopState(open_, changed, mode, hold, False) for n in range(1, 7)}


def inputs(now=T, supply=38.0, season=True, demands=None, surface=None, wants=None, **kw):
    return Inputs(now, supply, season, True, demands or {}, surface or {}, wants or {}, {}, **kw)


AUTO = {n: True for n in range(1, 7)}
OK = Guard("ok", None)


def demand(room, on=True, window=False, since=None, frost=False):
    return Demand(room, on, 20.0, 21.0, window, frost, T, since)


def test_guard_cuts_and_recovers():
    g = next_guard(OK, 48.1, 43, 48, T, 600)
    assert g.state == "cut"
    manual = states(mode="manual", hold=True)
    v = decide(cfg(), manual, g, inputs(), {n: False for n in range(1, 7)})
    assert all(not x.open and x.rule == "guard" for x in v.values())
    g = next_guard(g, 42.9, 43, 48, T + 10, 600)
    assert g.state == "cut"
    assert next_guard(g, 42.9, 43, 48, T + 10 + 599, 600).state == "cut"
    assert next_guard(g, 42.9, 43, 48, T + 10 + 600, 600).state == "ok"
    warn = next_guard(OK, 43.5, 43, 48, T, 600)
    assert warn.state == "warn"
    v = decide(cfg(), states(), warn, inputs(wants={1: True}), AUTO)
    assert v[1].open and v[1].rule == "room"


def test_cutoff_holds_while_sensor_unknown():
    g = next_guard(OK, 49, 43, 48, T, 600)
    for minutes in range(0, 21):
        g = next_guard(g, None, 43, 48, T + minutes * 60, 600)
    assert g.state == "cut"
    g = next_guard(g, 40, 43, 48, T + 21 * 60, 600)
    assert g.state == "cut"  # the 10 min only start once a reading is back under 43


def test_frost_beats_hold():
    s = states(open_=False, changed=T - 60, hold=False)
    v = decide(cfg(), s, OK, inputs(demands={"living_room": demand("living_room", frost=True)}), AUTO)
    assert v[1].open and v[1].rule == "frost"


def test_manual_loop_keeps_its_state():
    s = states(mode="manual", hold=False)
    v = decide(cfg(), s, OK, inputs(demands={"living_room": demand("living_room")}, wants={1: True}), {n: False for n in range(1, 7)})
    assert not v[1].open and v[1].rule == "manual"


def test_hold_beats_room():
    s = states(hold=True)
    v = decide(cfg(), s, OK, inputs(wants={1: False}), AUTO)
    assert v[1].open and v[1].rule == "hold"


def surface_on():
    c = cfg()
    return replace(c, settings=replace(c.settings, surface_limit=True))


def test_surface_closes_at_once():
    s = states(open_=True, changed=T - 300)
    v = decide(surface_on(), s, OK, inputs(surface={"bathroom": 29.0}, wants={6: True}), AUTO)
    assert not v[6].open and v[6].rule == "surface" and v[6].surface_closed
    s[6] = replace(s[6], open=False, surface_closed=True)
    v = decide(surface_on(), s, OK, inputs(surface={"bathroom": 28.5}, wants={6: True}), AUTO)
    assert not v[6].open and v[6].rule == "surface"
    v = decide(surface_on(), s, OK, inputs(surface={"bathroom": 28.0}, wants={6: True}), AUTO)
    assert v[6].open is False or v[6].rule != "surface"  # lifted; the minimum closed time may still hold it
    assert v[6].surface_closed is False


def test_window_pause_after_delay():
    s = states()
    w = {"living_room": demand("living_room", window=True, since=T - 14 * 60)}
    v = decide(cfg(), s, OK, inputs(demands=w, wants={1: True}), AUTO)
    assert v[1].open and v[1].rule == "room"
    w = {"living_room": demand("living_room", window=True, since=T - 15 * 60)}
    v = decide(cfg(), s, OK, inputs(demands=w, wants={1: True}), AUTO)
    assert not v[1].open and v[1].rule == "window"


def test_minimum_times_hold_room_logic():
    s = states(open_=True, changed=T - 59 * 60)
    v = decide(cfg(), s, OK, inputs(wants={1: False}), AUTO)
    assert v[1].open and "A loop stays open at least 60 min" in v[1].reason and v[1].until == T + 60
    assert v[1].reason.startswith("Waiting until ")
    s = states(open_=True, changed=T - 60 * 60)
    assert not decide(cfg(), s, OK, inputs(wants={1: False}), AUTO)[1].open
    s = states(open_=False, changed=T - 29 * 60)
    assert not decide(cfg(), s, OK, inputs(wants={1: True}), AUTO)[1].open
    s = states(open_=False, changed=T - 30 * 60)
    assert decide(cfg(), s, OK, inputs(wants={1: True}), AUTO)[1].open


def test_out_of_season_rests_with_relay_off():
    c = cfg()
    c = replace(c, loops={**c.loops, 2: replace(c.loops[2], valve_type="nc")})
    s = states(open_=False)
    v = decide(c, s, OK, inputs(season=False, wants={1: False}), AUTO)
    assert v[1].open and v[1].rule == "season"
    assert not v[2].open and v[2].rule == "season"


def test_controllable_needs_a_demand():
    c = cfg()
    i = inputs()
    assert controllable(1, c, i, set()) is False
    assert controllable(1, c, i, {"living_room"}) is True
    assert controllable(2, c, i, {"living_room"}) is False  # not mapped
    unlinked = replace(i, rt_linked=False)
    assert controllable(1, c, unlinked, {"living_room"}) is False


def test_surface_limit_is_off_by_default():
    s = states(open_=True, changed=T - 300)
    v = decide(cfg(), s, OK, inputs(surface={"bathroom": 35.0}, wants={6: True}), AUTO)
    assert v[6].open and v[6].rule == "room"


def test_window_pause_can_be_turned_off():
    c = cfg()
    c = replace(c, settings=replace(c.settings, window_pause=False))
    w = {"living_room": demand("living_room", window=True, since=T - 60 * 60)}
    v = decide(c, states(), OK, inputs(demands=w, wants={1: True}), AUTO)
    assert v[1].open and v[1].rule == "room"


def test_window_from_a_room_sensor():
    i = replace(inputs(wants={1: True}), windows={"living_room": T - 16 * 60})
    v = decide(cfg(), states(), OK, i, AUTO)
    assert not v[1].open and v[1].rule == "window"


def test_checks_run_in_order_and_name_the_one_that_decided():
    v = decide(cfg(), states(), OK, inputs(wants={1: True}), AUTO)[1]
    assert [c.key for c in v.checks] == ["guard", "hand", "season", "window", "room"]
    assert [c.state for c in v.checks] == ["pass", "pass", "pass", "pass", "decides"]
    assert v.checks[-1].text.startswith("Wants it open")


def test_a_minimum_time_decides_and_names_its_setting():
    s = states(open_=False, changed=T - 10 * 60)
    v = decide(cfg(), s, OK, inputs(wants={1: True}, clock=lambda t: f"@{int(t - T)}"), AUTO)[1]
    assert not v.open and v.until == T + 20 * 60
    assert [c.state for c in v.checks][-2:] == ["says", "decides"]
    assert v.checks[-1].key == "minimum" and "A loop stays closed at least 30 min" in v.checks[-1].text
    assert v.reason == "Waiting until @1200 · A loop stays closed at least 30 min (closed at @-600)"


def test_a_hold_stops_the_list_at_the_hand_check():
    v = decide(cfg(), states(hold=False), OK, inputs(wants={1: True}), AUTO)[1]
    assert [c.key for c in v.checks] == ["guard", "hand"] and v.checks[-1].state == "decides"


def test_the_owners_change_skips_the_minimum_time_for_the_loops_it_moves():
    s = states(open_=False, changed=T - 10 * 60)
    why = "you set Most loops open at once to 2"
    v = decide(cfg(), s, OK, inputs(wants={1: True, 6: True}, user_change=why, prev_room_wants={1: False, 6: True}), AUTO)
    assert v[1].open and v[1].skipped and v[1].reason.endswith("applied now: " + why)
    assert v[1].checks[-1].state == "skipped" and v[1].checks[-2].state == "decides"
    # Loop 6 wanted open before the change too: the change did not move it, so it still waits.
    assert not v[6].open and not v[6].skipped


def test_setting_a_loop_back_to_auto_skips_its_minimum_time():
    s = states(open_=True, changed=T - 10 * 60)
    v = decide(cfg(), s, OK, inputs(wants={1: False}, user_change="you set it back to Auto",
                                    user_loops=frozenset({1}), prev_room_wants={1: False}), AUTO)[1]
    assert not v.open and v.skipped


def test_without_the_owners_change_room_logic_still_waits():
    s = states(open_=False, changed=T - 10 * 60)
    v = decide(cfg(), s, OK, inputs(wants={1: True}, prev_room_wants={1: False}), AUTO)[1]
    assert not v.open and not v.skipped


def test_an_always_open_loop_held_closed_by_hand_stays_closed_and_rests_out_of_season():
    """The always-open loop's wish comes from room logic: a hand hold and the season still come first."""
    c = cfg()
    c = replace(c, loops={**c.loops, 1: replace(c.loops[1], always_open=True)})
    v = decide(c, states(hold=False), OK, inputs(wants={1: True}), AUTO)
    assert not v[1].open and v[1].rule == "hold"
    v = decide(c, states(), OK, inputs(season=False, wants={1: True}), AUTO)
    assert v[1].rule == "season"
