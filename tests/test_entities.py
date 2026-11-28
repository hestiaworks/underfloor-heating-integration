"""Entities: the contract's unique ids, valve states and problem sensors."""

from homeassistant.helpers import entity_registry as er

from custom_components.underfloor_heating.const import DOMAIN
from custom_components.underfloor_heating.diagnostics import PROBLEM_KEYS

SUFFIXES = ["supply_temperature", "return_temperature", "pump", "heat_output", "floor_minimum", "status"] + \
    [f"loop_{n}_valve" for n in range(1, 7)] + [f"loop_{n}_flow" for n in range(1, 7)] + \
    [f"problem_{k}" for k in PROBLEM_KEYS]


def entity_id(hass, entry, suffix):
    reg = er.async_get(hass)
    for platform in ("sensor", "binary_sensor"):
        found = reg.async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{suffix}")
        if found:
            return found
    return None


async def test_unique_ids_are_the_contract(hass, ufh):
    missing = [s for s in SUFFIXES if entity_id(hass, ufh, s) is None]
    assert missing == []


async def test_valve_entity_states_and_attributes(hass, ufh):
    state = hass.states.get(entity_id(hass, ufh, "loop_2_valve"))
    assert state.state == "closed"
    a = state.attributes
    assert a["name"] == "Loop 2" and a["wanted"] == "closed" and a["manual"] is True and a["rooms"] == []
    assert "reason" in a
    assert hass.states.get(entity_id(hass, ufh, "loop_1_valve")).state == "open"
    assert hass.states.get(entity_id(hass, ufh, "loop_1_flow")).state == "unknown"  # not calibrated


async def test_manifold_values(hass, ufh):
    assert float(hass.states.get(entity_id(hass, ufh, "supply_temperature")).state) == 38.0
    assert float(hass.states.get(entity_id(hass, ufh, "return_temperature")).state) == 32.0
    assert hass.states.get(entity_id(hass, ufh, "status")).state == "Heating"
    assert hass.states.get(entity_id(hass, ufh, "pump")).state == "unknown"  # no plug yet


async def test_problem_sensors_have_severity(hass, ufh):
    state = hass.states.get(entity_id(hass, ufh, "problem_calibration"))
    assert state.state == "on" and state.attributes["severity"] == "info"
    assert hass.states.get(entity_id(hass, ufh, "problem_supply_cutoff")).state == "off"


async def test_valve_attributes_name_the_rooms(hass, ufh):
    from dataclasses import replace

    from custom_components.underfloor_heating.model import Room

    runtime = hass.data[DOMAIN][ufh.entry_id]
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, 1: replace(cfg.loops[1], rooms=["bath"])},
                                   rooms={"bath": Room("bath", "Bathroom", "local", order=[1])})
    await runtime.coordinator.evaluate("test")
    await hass.async_block_till_done()
    assert hass.states.get(entity_id(hass, ufh, "loop_1_valve")).attributes["room_names"] == ["Bathroom"]
