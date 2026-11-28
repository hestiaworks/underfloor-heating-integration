"""Findings of the final review, each pinned by a test."""

import asyncio
from dataclasses import replace
from datetime import timedelta

from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.underfloor_heating.const import DOMAIN
from custom_components.underfloor_heating.decide import Demand
from custom_components.underfloor_heating.model import Room
from custom_components.underfloor_heating.pump import pump_wanted
from custom_components.underfloor_heating.store import Link


def rt(hass, entry):
    return hass.data[DOMAIN][entry.entry_id]


async def advance(hass, freezer, minutes):
    for _ in range(int(minutes)):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()


def map_bathroom(runtime, n=6):
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, n: replace(cfg.loops[n], rooms=["bathroom"])},
                                   rooms={"bathroom": Room("bathroom", "Bathroom", "rt", order=[n])})
    runtime.store.links["room_thermostat"] = Link("rt", "0.18.0")


def demand(on=True, frost=False):
    return Demand("bathroom", on, 20.0, 22.0, False, frost, dt_util.utcnow().timestamp())


async def test_late_report_of_own_write_is_not_outside(hass, house, ufh):
    """I1: two writes to one relay inside Zigbee's report latency."""
    house.delay = 0.05
    c = rt(hass, ufh).coordinator
    await c.isolate(2)
    await c.isolate(3)
    await asyncio.sleep(0.3)
    await hass.async_block_till_done()
    await c.restore()
    await asyncio.sleep(0.3)
    await hass.async_block_till_done()
    store = rt(hass, ufh).store
    assert not any("outside the module" in e.why for e in store.log)
    assert (store.loops[1].hold, store.loops[2].hold, store.loops[3].hold) == (True, False, False)


async def test_restart_keeps_room_demands(hass, house, ufh, freezer):
    """I2: a loop Room Thermostat holds open stays open across a restart."""
    runtime = rt(hass, ufh)
    map_bathroom(runtime)
    c = runtime.coordinator
    await c.set_demand(demand(True))
    await c.set_loop(6, "auto")
    for _ in range(81):  # Room Thermostat renews every minute
        await advance(hass, freezer, 1)
        await c.set_demand(demand(True))
    assert house.relay(6) == "off"
    await hass.config_entries.async_reload(ufh.entry_id)
    await hass.async_block_till_done()
    after = rt(hass, ufh)
    assert house.relay(6) == "off"  # still open


async def test_handover_during_setup_keeps_the_real_state(hass, house, ufh):
    """I3: the room's first demand arrives while Setup has other loops closed."""
    runtime = rt(hass, ufh)
    map_bathroom(runtime, n=1)
    c = runtime.coordinator
    await c.isolate(3)
    await c.set_demand(Demand("bathroom", True, 20.0, 22.0, False, False, dt_util.utcnow().timestamp()))
    await c.restore()
    await hass.async_block_till_done()
    assert runtime.store.loops[1].hold is True and house.relay(1) == "off"


async def test_setup_override_expires_and_yields_to_frost(hass, house, ufh, freezer):
    """I4: a Setup left open does not keep five loops closed for ever."""
    runtime = rt(hass, ufh)
    map_bathroom(runtime)
    c = runtime.coordinator
    await c.isolate(3)
    assert "setup_override" in [p.key for p in c.problems]
    await c.set_demand(demand(True, frost=True))
    assert house.relay(6) == "off"  # frost opens it despite Setup
    await advance(hass, freezer, 31)
    assert c.override is None
    assert house.relay(1) == "off" and house.relay(5) == "off"


async def test_bad_pump_plug_never_stops_the_pass(hass, house, ufh):
    """I5: a plug id without a dot, or a plug that refuses, breaks nothing else."""
    runtime = rt(hass, ufh)
    runtime.store.config = replace(runtime.store.config, settings=replace(runtime.store.config.settings, pump_plug="pumpplug"))
    house.set_supply(45)
    await hass.async_block_till_done()
    await runtime.coordinator.evaluate("test")
    assert "supply_high" in [p.key for p in runtime.coordinator.problems]


async def test_settings_reject_bad_entity_ids_and_loops(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "underfloor_heating/settings/get"})
    cfg = (await client.receive_json())["result"]
    for n, broken in enumerate([
        {**cfg, "settings": {**cfg["settings"], "pump_plug": "pumpplug"}},
        {**cfg, "supply": "nodot"},
        {**cfg, "loops": {**cfg["loops"], "7": {**cfg["loops"]["1"], "n": 7}}},
        {**cfg, "settings": {**cfg["settings"], "mixing": "hot"}},
    ], 2):
        await client.send_json({"id": n, "type": "underfloor_heating/settings/save", "config": broken})
        assert not (await client.receive_json())["success"], n


def test_pump_keeps_running_while_valves_unknown():
    """I6: a Zigbee drop is not 'every loop closed'."""
    valves = {n: "unknown" for n in range(1, 7)}
    assert pump_wanted(valves, 0.0, None, 10_000.0, 180, 180, False) is True


async def test_nan_supply_never_lifts_a_cutoff(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    house.set_supply(49)
    await hass.async_block_till_done()
    assert runtime.store.guard.state == "cut"
    house.set_supply("nan")
    await hass.async_block_till_done()
    await advance(hass, freezer, 12)
    assert runtime.store.guard.state == "cut"
