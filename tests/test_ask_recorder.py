"""Working out the floor's request from what the recorder holds."""

from datetime import timedelta

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

from custom_components.underfloor_heating.const import DOMAIN

ASKED = "sensor.boiler_flow_sent"
SUPPLY = "sensor.under_floor_heating_temperature_supply"


@pytest.mark.recorder
async def test_worked_out_from_recorded_history(hass, house, freezer):
    er.async_get(hass).async_get_or_create("sensor", "ebus_boiler", "boiler-entry_flow_request",
                                           suggested_object_id="boiler_flow_sent")
    entry = MockConfigEntry(domain=DOMAIN, title="Underfloor heating", unique_id=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    # Loops 1, 5, 6 are open in the fake house. Three hours at each temperature.
    for asked, supply in ((37, 27.3), (40, 28.6), (42, 29.1)):
        hass.states.async_set(ASKED, str(asked))
        hass.states.async_set(SUPPLY, str(supply))
        await hass.async_block_till_done()
        await async_wait_recording_done(hass)
        freezer.tick(timedelta(hours=3))
    hass.states.async_set(SUPPLY, "29.1", {"changed": True})
    await async_wait_recording_done(hass)
    runtime = hass.data[DOMAIN][entry.entry_id]
    from dataclasses import replace  # the house's valve: 32 °C
    runtime.store.config = replace(runtime.store.config, settings=replace(runtime.store.config.settings, mixing=32,
                                                                          floor_margin=5, guard_warn=35, guard_cut=38))
    await runtime.coordinator.work_out_ask()
    levels = {lv["asked"]: lv for lv in runtime.store.ask["levels"]}
    assert set(levels) == {37, 40, 42}
    assert levels[37]["supply"] == 27.3 and levels[40]["supply"] == 28.6 and levels[42]["supply"] == 29.1
    assert 2.8 <= levels[40]["hours"] <= 3.0  # minus the 5 min settling after each change
    d = runtime.store.ask["decision"]
    assert (d["flow"], d["state"]) == (42, "rising")
    assert runtime.coordinator.asked_flow() == 42
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
