"""Running the manifold against the fake valve board."""

from dataclasses import replace
from datetime import timedelta

import pytest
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
    assert (data["source"], data["kind"], data["flow"], data["label"]) == ("underfloor_heating.floor_minimum", "fixed", 42, "Floor loops")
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


async def test_floor_asks_the_worked_out_temperature_and_resends_when_it_changes(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    calls = boiler(hass, runtime)
    runtime.store.ask = {"decision": {"flow": 44, "state": "worked_out", "chosen": 44, "best": 36.6}}
    await runtime.coordinator.evaluate("test")
    assert calls[-1][1]["flow"] == 44
    runtime.store.ask["decision"]["flow"] = 45
    n = len(calls)
    await runtime.coordinator.evaluate("worked out again")  # sooner than the 60 s renewal
    assert len(calls) == n + 1 and calls[-1][1]["flow"] == 45


async def test_fixed_mode_asks_the_fixed_value(hass, house, ufh):
    runtime = rt(hass, ufh)
    calls = boiler(hass, runtime)
    s = runtime.store.config.settings
    runtime.store.ask = {"decision": {"flow": 44, "state": "worked_out", "chosen": 44, "best": 36.6}}
    runtime.store.config = replace(runtime.store.config, settings=replace(s, ask_mode="fixed", ask_fixed=47))
    await runtime.coordinator.evaluate("test")
    assert calls[-1][1]["flow"] == 47
    runtime.store.config = replace(runtime.store.config, settings=replace(s, ask_mode="fixed", ask_fixed=None))
    await runtime.coordinator.evaluate("test")
    assert calls[-1][1]["flow"] == 42  # mixing 38 + margin 4


async def test_check_steps_through_its_plan_while_a_loop_is_open(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    calls = boiler(hass, runtime)
    c = runtime.coordinator
    await c.start_check()
    assert c.ask_check["plan"] == [39, 40, 42, 44, 46]
    assert calls[-1][1]["flow"] == 39
    await advance(hass, freezer, 36)  # 5 min settling, then 30 min of floor water
    assert calls[-1][1]["flow"] == 40
    for loop in (1, 5, 6):  # every loop closed: the check waits
        await c.set_loop(loop, "closed")
    await advance(hass, freezer, 45)
    assert c.ask_check["i"] == 1
    for loop in (1, 5, 6):
        await c.set_loop(loop, "open")
    await advance(hass, freezer, 150)
    assert c.ask_check is None  # done: worked out again
    assert runtime.store.ask["computed_at"] is not None


async def test_check_step_counts_only_settled_time(hass, house, ufh, freezer):
    """5 min settling after the asked value changes, like the working-out: 30 min usable needs 35."""
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    await c.start_check()
    await advance(hass, freezer, 33)
    assert c.ask_check["i"] == 0
    await advance(hass, freezer, 4)
    assert c.ask_check["i"] == 1


async def test_check_step_settles_again_when_a_loop_opens(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    await c.start_check()
    await advance(hass, freezer, 20)  # 15 min counted
    for loop in (1, 5, 6):
        await c.set_loop(loop, "closed")
    await advance(hass, freezer, 10)
    for loop in (1, 5, 6):
        await c.set_loop(loop, "open")
    await advance(hass, freezer, 21)  # 3 min opening, 5 min settling, then 13 more: 28
    assert c.ask_check["i"] == 0
    await advance(hass, freezer, 4)
    assert c.ask_check["i"] == 1


async def test_check_step_waits_for_the_pump(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    hass.states.async_set("switch.manifold_pump_plug", "unavailable")
    runtime.store.config = replace(runtime.store.config, settings=replace(
        runtime.store.config.settings, pump_plug="switch.manifold_pump_plug"))
    await c.start_check()
    await advance(hass, freezer, 45)
    assert c.ask_check["i"] == 0  # the plug says nothing: the pump may be off
    hass.states.async_set("switch.manifold_pump_plug", "on")
    await advance(hass, freezer, 32)
    assert c.ask_check["i"] == 1


async def test_check_step_ignores_time_out_of_season(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    runtime.store.config = replace(runtime.store.config, settings=replace(runtime.store.config.settings, season=False))
    await c.start_check()
    await advance(hass, freezer, 45)
    assert c.ask_check["i"] == 0  # nothing asked of the boiler: nothing learned


async def test_check_step_ignores_the_summer_exercise(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    boiler(hass, runtime)
    c = runtime.coordinator
    await c.start_check()
    await c.run_exercise()
    await advance(hass, freezer, 45)
    assert c.ask_check["i"] == 0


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


async def test_stopping_a_check_goes_back_to_the_worked_out_value(hass, house, ufh):
    runtime = rt(hass, ufh)
    calls = boiler(hass, runtime)
    runtime.store.ask = {"decision": {"flow": 44, "state": "worked_out", "chosen": 44, "best": 36.6}}
    await runtime.coordinator.start_check()
    assert calls[-1][1]["flow"] == 40
    await runtime.coordinator.stop_check()
    assert calls[-1][1]["flow"] == 44


async def test_worked_out_with_no_recorder_keeps_the_starting_point(hass, house, ufh):
    runtime = rt(hass, ufh)
    await runtime.coordinator.work_out_ask()
    assert runtime.store.ask["decision"]["state"] == "collecting"
    assert runtime.store.ask["decision"]["flow"] == 42
    assert runtime.coordinator.asked_flow() == 42


async def test_check_refused_in_fixed_mode_and_not_restarted(hass, house, ufh):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    runtime.store.config = replace(runtime.store.config, settings=replace(runtime.store.config.settings, ask_mode="fixed"))
    assert await c.start_check() is False and c.ask_check is None
    runtime.store.config = replace(runtime.store.config, settings=replace(runtime.store.config.settings, ask_mode="auto"))
    assert await c.start_check() is True
    c.ask_check["i"] = 2
    assert await c.start_check() is False and c.ask_check["i"] == 2


async def test_no_work_after_unload(hass, house, ufh):
    runtime = rt(hass, ufh)
    calls = boiler(hass, runtime)
    await hass.config_entries.async_unload(ufh.entry_id)
    await hass.async_block_till_done()
    n = len(calls)
    await runtime.coordinator.evaluate("late")
    await runtime.coordinator.work_out_ask()
    assert len(calls) == n
