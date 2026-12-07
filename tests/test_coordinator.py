"""Running the manifold against the fake valve board."""

from dataclasses import replace
from datetime import timedelta

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.underfloor_heating.const import DOMAIN
from custom_components.underfloor_heating.decide import Demand
from custom_components.underfloor_heating.model import Room
from custom_components.underfloor_heating.store import Link

R = "switch.under_floor_heating_relay_{}"


def rt(hass, entry):
    return hass.data[DOMAIN][entry.entry_id]


async def setup(hass):
    entry = MockConfigEntry(domain=DOMAIN, title="Underfloor heating", unique_id=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def advance(hass, freezer, minutes):
    for _ in range(int(minutes)):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()


def boiler(hass, runtime):
    calls = []

    async def request(call):
        calls.append(("request", dict(call.data)))

    async def cancel(call):
        calls.append(("cancel", dict(call.data)))

    hass.services.async_register("ebus_boiler", "request_heat", request)
    hass.services.async_register("ebus_boiler", "cancel_heat", cancel)
    runtime.store.links["ebus_boiler"] = Link("boiler-entry", "0.1.6")
    return calls


async def test_first_start_moves_nothing(hass, house, ufh):
    loops = rt(hass, ufh).store.loops
    assert {n: (s.mode, s.hold, s.open) for n, s in loops.items()} == {
        1: ("manual", True, True), 2: ("manual", False, False), 3: ("manual", False, False),
        4: ("manual", False, False), 5: ("manual", True, True), 6: ("manual", True, True)}
    assert house.calls == []


async def test_relays_unavailable_at_start_then_written(hass, house):
    for n in range(1, 7):
        house.unavailable(n)
    entry = await setup(hass)
    c = rt(hass, entry).coordinator
    assert set(c.valves.values()) == {"unknown"}
    await c.set_loop(1, "closed")
    assert house.calls == []
    house.available(1, False)
    await hass.async_block_till_done()
    assert house.calls == [("turn_on", R.format(1))]
    house.available(2, True)
    await hass.async_block_till_done()
    assert rt(hass, entry).store.loops[2].hold is False
    assert len(house.calls) == 1


async def test_manual_close_writes_relay_on(hass, house, ufh):
    await rt(hass, ufh).coordinator.set_loop(1, "closed")
    await hass.async_block_till_done()
    assert house.calls == [("turn_on", R.format(1))]
    assert house.relay(1) == "on"


async def test_outside_change_becomes_manual(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    house.flip(2, False)
    await hass.async_block_till_done()
    assert runtime.store.loops[2].hold is True
    assert any("changed outside the module" in e.why for e in runtime.store.log)
    await advance(hass, freezer, 5)
    assert house.calls == []
    assert house.relay(2) == "off"


async def test_guard_cut_closes_every_loop_and_cancels_request(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    calls = boiler(hass, runtime)
    await runtime.coordinator.evaluate("test")
    assert calls[-1][0] == "request"
    house.set_supply(48.6)
    await hass.async_block_till_done()
    assert all(house.relay(n) == "on" for n in range(1, 7))
    assert calls[-1][0] == "cancel"
    house.set_supply(40)
    await hass.async_block_till_done()
    await advance(hass, freezer, 9)
    assert house.relay(1) == "on"
    await advance(hass, freezer, 2)
    assert (house.relay(1), house.relay(5), house.relay(6), house.relay(2)) == ("off", "off", "off", "on")


async def test_floor_minimum_requested_while_open(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    calls = boiler(hass, runtime)
    await runtime.coordinator.evaluate("test")
    kind, data = calls[-1]
    assert kind == "request"
    assert (data["source"], data["kind"], data["flow"], data["label"]) == ("underfloor_heating.floor_minimum", "fixed", 46, "Floor loops")
    n = len(calls)
    await advance(hass, freezer, 1)
    assert len(calls) == n + 1 and calls[-1][0] == "request"
    for loop in (1, 5, 6):
        await runtime.coordinator.set_loop(loop, "closed")
    await hass.async_block_till_done()
    assert calls[-1] == ("cancel", {"source": "underfloor_heating.floor_minimum"})
    calls.clear()
    runtime.store.config = replace(runtime.store.config, settings=replace(runtime.store.config.settings, season=False))
    await runtime.coordinator.set_loop(1, "open")
    await advance(hass, freezer, 2)
    assert not [c for c in calls if c[0] == "request"]


async def test_minimum_times_survive_restart(hass, house, freezer):
    entry = await setup(hass)
    runtime = rt(hass, entry)
    c = runtime.coordinator
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, 6: replace(cfg.loops[6], rooms=["bathroom"])},
                                   rooms={"bathroom": Room("bathroom", "Bathroom", "rt", order=[6])})
    runtime.store.links["room_thermostat"] = Link("rt-entry", "0.18.0")
    await c.set_loop(6, "closed")
    await advance(hass, freezer, 31)

    def demand(on):
        return Demand("bathroom", on, 20.0, 22.0, False, False, dt_util.utcnow().timestamp())

    await c.set_demand(demand(True))
    assert runtime.store.loops[6].mode == "auto" and runtime.store.loops[6].hold is False
    await c.set_loop(6, "auto")
    await hass.async_block_till_done()
    assert house.relay(6) == "off"  # open
    await advance(hass, freezer, 20)

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    c = rt(hass, entry).coordinator
    await c.set_demand(demand(False))
    await advance(hass, freezer, 39)
    await c.set_demand(demand(False))
    assert house.relay(6) == "off"
    await advance(hass, freezer, 2)
    await c.set_demand(demand(False))
    await hass.async_block_till_done()
    assert house.relay(6) == "on"  # closed, 61 min after it opened


async def test_the_owners_change_applies_at_once_and_says_so(hass, house, freezer):
    from custom_components.underfloor_heating.websocket import _save_config

    entry = await setup(hass)
    runtime = rt(hass, entry)
    c = runtime.coordinator
    cfg = runtime.store.config
    living = Room("living", "Living room", "rt", order=[5, 6], most_open=1)
    runtime.store.config = replace(cfg, loops={**cfg.loops, 5: replace(cfg.loops[5], rooms=["living"]),
                                               6: replace(cfg.loops[6], rooms=["living"])},
                                   rooms={"living": living})
    runtime.store.links["room_thermostat"] = Link("rt-entry", "0.18.0")
    await c.set_demand(Demand("living", True, 21.4, 22.0, False, False, dt_util.utcnow().timestamp()))
    for n in (5, 6):
        await c.set_loop(n, "auto")
    await hass.async_block_till_done()
    assert house.relay(5) == "off" and house.relay(6) == "on"  # 5 leads; 6 closed at once (set back to Auto)
    await advance(hass, freezer, 5)
    six = next(x for x in c.verdicts[6].checks if x.key == "room")
    assert six.state == "decides" and not c.verdicts[6].skipped

    cfg = runtime.store.config
    await _save_config(hass, replace(cfg, rooms={"living": replace(living, most_open=2)}))
    await hass.async_block_till_done()
    assert house.relay(6) == "off"  # open now, 5 min after it closed: no 60 min wait
    last = runtime.store.log[-1]
    assert last.what == "Loop 6 opened" and last.why.endswith("applied now: you set Most loops open at once to 2")
    assert c.applied["what"] == "you set Most loops open at once to 2" and c.applied["loops"] == {6: True}


async def test_exercise_moves_each_loop_out_of_season(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    runtime.store.config = replace(runtime.store.config, settings=replace(runtime.store.config.settings, season=False))
    c = runtime.coordinator
    await c.run_exercise()
    await hass.async_block_till_done()
    assert house.relay(1) == "on"  # loop 1 (open) closes for its 10 min
    await advance(hass, freezer, 10)
    assert house.relay(1) == "off" and house.relay(2) == "off"  # loop 2 (closed) opens
    await advance(hass, freezer, 50)
    assert [house.relay(n) for n in range(1, 7)] == ["off", "on", "on", "on", "off", "off"]
    assert runtime.store.exercise_last is not None and c.exercise is None


@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")  # three minutes that stay on one day
async def test_day_stats_accumulate(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    await advance(hass, freezer, 3)
    today = dt_util.as_local(dt_util.utcnow()).date().isoformat()
    day = runtime.store.days[today]
    assert day.open_min.get(1, 0) >= 2 and day.open_min.get(2, 0) == 0


async def test_window_sensor_pauses_a_room_loop(hass, house, freezer):
    entry = await setup(hass)
    runtime = rt(hass, entry)
    c = runtime.coordinator
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, 6: replace(cfg.loops[6], rooms=["bathroom"])},
                                   rooms={"bathroom": Room("bathroom", "Bathroom", "rt", order=[6], window_sensor="binary_sensor.bath_window")})
    runtime.store.links["room_thermostat"] = Link("rt-entry", "0.18.0")
    hass.states.async_set("binary_sensor.bath_window", "off")
    c.config_changed()

    def demand():
        return Demand("bathroom", True, 20.0, 22.0, False, False, dt_util.utcnow().timestamp())

    await c.set_demand(demand())
    await c.set_loop(6, "auto")
    for _ in range(61):
        await advance(hass, freezer, 1)
        await c.set_demand(demand())
    assert house.relay(6) == "off"
    hass.states.async_set("binary_sensor.bath_window", "on")
    await hass.async_block_till_done()
    for _ in range(14):
        await advance(hass, freezer, 1)
        await c.set_demand(demand())
    assert house.relay(6) == "off"
    for _ in range(2):
        await advance(hass, freezer, 1)
        await c.set_demand(demand())
    assert house.relay(6) == "on"  # paused 15 min after the window opened


async def test_fixed_mode_asks_the_fixed_value(hass, house, ufh):
    runtime = rt(hass, ufh)
    calls = boiler(hass, runtime)
    s = runtime.store.config.settings
    runtime.store.config = replace(runtime.store.config, settings=replace(s, ask_mode="fixed", ask_fixed=47))
    await runtime.coordinator.evaluate("test")
    assert calls[-1][1]["flow"] == 47
    runtime.store.config = replace(runtime.store.config, settings=replace(s, ask_mode="fixed", ask_fixed=None))
    await runtime.coordinator.evaluate("test")
    assert calls[-1][1]["flow"] == 42  # mixing 38 + margin 4


async def test_asked_temperature_read_from_the_linked_boiler(hass, house, ufh):
    from homeassistant.helpers import entity_registry as er

    runtime = rt(hass, ufh)
    c = runtime.coordinator
    reg = er.async_get(hass)
    linked = reg.async_get_or_create("sensor", "ebus_boiler", "boiler-entry_flow_request").entity_id
    reg.async_get_or_create("sensor", "ebus_boiler", "other-entry_flow_request")
    assert "asked" not in c._ask_ids()  # two boilers, none linked: neither is guessed
    runtime.store.links["ebus_boiler"] = Link("boiler-entry", "0.1.11")
    assert c._ask_ids()["asked"] == linked
    runtime.store.links["ebus_boiler"] = Link("gone-entry", "0.1.11")
    assert "asked" not in c._ask_ids()


async def test_asked_temperature_from_the_only_boiler_when_unlinked(hass, house, ufh):
    from homeassistant.helpers import entity_registry as er

    c = rt(hass, ufh).coordinator
    only = er.async_get(hass).async_get_or_create("sensor", "ebus_boiler", "boiler-entry_flow_request").entity_id
    assert c._ask_ids()["asked"] == only


async def test_no_work_after_unload(hass, house, ufh):
    runtime = rt(hass, ufh)
    calls = boiler(hass, runtime)
    await hass.config_entries.async_unload(ufh.entry_id)
    await hass.async_block_till_done()
    n = len(calls)
    await runtime.coordinator.evaluate("late")
    assert len(calls) == n


async def test_adaptive_starts_then_steps_up_while_the_floor_water_is_short(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    calls = boiler(hass, runtime)
    c = runtime.coordinator
    await c.evaluate("test")
    assert calls[-1][1]["flow"] == 46  # start: mixing 38 + 8
    house.set_supply(33.0)  # wanted 35 (mixing 38 − 3): short
    await hass.async_block_till_done()
    await advance(hass, freezer, 26)
    assert calls[-1][1]["flow"] == 48
    steps = c.ad_info()["steps"]
    assert [x["kind"] for x in steps] == ["start", "up"] and "33.0" in steps[-1]["why"]
    assert any("48" in e.what for e in runtime.store.log)


async def test_adaptive_forgets_when_every_loop_closes_and_on_a_mode_change(hass, house, ufh):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    await c.evaluate("test")
    assert c.ad_state().flow == 46
    for loop in (1, 5, 6):
        await c.set_loop(loop, "closed")
    await hass.async_block_till_done()
    assert c.ad_state().flow is None
    await c.set_loop(1, "open")
    await hass.async_block_till_done()
    assert c.ad_state().flow == 46
    assert c.ad_state().steps[-1].why.startswith("Loop 1") and "opened: started at 46" in c.ad_state().steps[-1].why

    # A value remembered for one open loop is what the step says it started at.
    for loop in (1,):
        await c.set_loop(loop, "closed")
    await hass.async_block_till_done()
    runtime.store.ask["adaptive"] = {**c.ad_state().to_dict(), "memory": {"1": 44}}
    await c.set_loop(1, "open")
    await hass.async_block_till_done()
    last = c.ad_state().steps[-1]
    assert c.ad_state().flow == 44 and last.kind == "remembered"
    assert "opened: started at 44 °C, which held before with 1 open" in last.why
    runtime.store.config = replace(runtime.store.config, settings=replace(runtime.store.config.settings, ask_mode="fixed"))
    c.config_changed()
    await hass.async_block_till_done()
    assert c.ad_state().flow is None



async def test_adaptive_hears_loops_opening_while_others_stay_open(hass, house, ufh):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    await c.set_loop(1, "closed")
    await hass.async_block_till_done()
    await c.evaluate("test")
    loops = c.ad_state().loops
    assert loops and 1 not in loops
    # A value that held before with one more loop open: asked at once when loop 1 opens.
    runtime.store.ask["adaptive"] = {**c.ad_state().to_dict(), "memory": {str(len(loops) + 1): 44}}
    await c.set_loop(1, "open")
    await hass.async_block_till_done()
    st = c.ad_state()
    assert 1 in st.loops and st.flow == 44
    assert st.steps[-1].kind == "remembered" and st.steps[-1].why.startswith("Loop 1 opened")
    info = c.ad_info()
    assert info["down_checks"] == 2 and info["memory"] == {str(len(loops) + 1): 44}
    assert "gain" not in info and "lower_s" not in info and info["hot_water"] is False


async def test_adaptive_starts_afresh_after_a_restart_and_drops_learned_data(hass, house, ufh):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    runtime.store.ask = {"levels": [1], "decision": {"flow": 45}, "adaptive": {"flow": 44, "phase": "holding"}}
    await c.async_start()
    assert "levels" not in runtime.store.ask and "decision" not in runtime.store.ask
    assert c.ad_state().flow == 46  # the first pass opened it again at the start
    assert c.ad_state().steps[-1].why == "Restarted: started again at 46 °C"  # no loop moved



async def test_a_restart_starts_from_the_value_remembered_for_the_open_loops(hass, house, ufh):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    await c.evaluate("test")
    n = len(c.ad_state().loops)
    runtime.store.ask = {"adaptive": {"flow": 40, "phase": "holding", "memory": {str(n): 44}, "memory_want": 29}}
    await c.async_start()
    assert c.ad_state().flow == 44
    assert c.ad_state().steps[-1].why == f"Restarted: started again at 44 °C, which held before with {n} open"


STATUS = "sensor.boiler_status_code"


def status(hass, code, phase=None):
    reg = er.async_get(hass)
    if reg.async_get(STATUS) is None:
        reg.async_get_or_create("sensor", "ebus_boiler", "boiler-entry_status_code", suggested_object_id="boiler_status_code")
    hass.states.async_set(STATUS, code, {"phase": phase} if phase else {})


async def test_hot_water_for_the_taps_is_read_from_the_linked_boiler(hass, house, ufh):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    assert c._hot_water(1000.0) is False  # no status sensor
    status(hass, "S.4", "heating")
    assert c._hot_water(1000.0) is False
    status(hass, "S.14", "hot_water")
    assert c._hot_water(1060.0) is True
    status(hass, "unknown")  # the status flickers to unknown mid-run: still hot water
    assert c._hot_water(1060.0 + 14 * 60) is True
    assert c._hot_water(1060.0 + 16 * 60) is False  # not known for longer than 15 min


async def test_hot_water_minutes_are_not_counted(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    status(hass, "S.4", "heating")
    await c.evaluate("test")
    await advance(hass, freezer, 8)
    counted = c.ad_state().secs
    assert counted > 0
    status(hass, "S.14", "hot_water")
    await advance(hass, freezer, 5)
    assert c.ad_state().secs == counted and c.ad_info()["hot_water"] is True
    status(hass, "S.4", "heating")
    await advance(hass, freezer, 4)  # the 5 min after it settle
    assert c.ad_state().secs == counted and c.ad_info()["hot_water"] is False
    await advance(hass, freezer, 3)
    assert c.ad_state().secs > counted


async def test_the_hot_water_note_goes_when_every_loop_closes(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    status(hass, "S.14", "hot_water")
    await c.evaluate("test")
    await advance(hass, freezer, 1)
    assert c.ad_info()["hot_water"] is True
    for loop in (1, 5, 6):
        await c.set_loop(loop, "closed")
    await hass.async_block_till_done()
    assert c.ad_state().flow is None and c.ad_info()["hot_water"] is False
