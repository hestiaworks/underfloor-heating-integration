"""The services other modules and the page call."""

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.underfloor_heating.const import DOMAIN


def runtime(hass, entry):
    return hass.data[DOMAIN][entry.entry_id]


async def link(hass, domain, version):
    return await hass.services.async_call(DOMAIN, "link", {"domain": domain, "entry_id": "other", "version": version},
                                          blocking=True, return_response=True)


async def test_link_answers_with_own_entry(hass, ufh):
    reply = await link(hass, "ebus_boiler", "0.1.6")
    assert reply == {"entry_id": ufh.entry_id, "version": "0.6.2"}
    assert runtime(hass, ufh).store.links["ebus_boiler"].version == "0.1.6"


async def test_link_refuses_old_room_thermostat(hass, ufh):
    with pytest.raises(ServiceValidationError, match="0.24.0"):
        await link(hass, "room_thermostat", "0.23.0")


async def test_link_refused_while_relay_is_a_heater(hass, ufh):
    reg = er.async_get(hass)
    e = reg.async_get_or_create("climate", "room_thermostat", "living_room", suggested_object_id="living_room")
    hass.states.async_set(e.entity_id, "heat", {"friendly_name": "Living room",
                                                "heaters": ["switch.under_floor_heating_relay_2"]})
    with pytest.raises(ServiceValidationError, match="Living room"):
        await link(hass, "room_thermostat", "0.24.0")


async def test_unlink(hass, ufh):
    await link(hass, "ebus_boiler", "0.1.6")
    await hass.services.async_call(DOMAIN, "unlink", {"domain": "ebus_boiler"}, blocking=True, return_response=True)
    assert "ebus_boiler" not in runtime(hass, ufh).store.links


async def test_set_room_demand_needs_link(hass, ufh):
    data = {"room": "living_room", "demand": True, "temperature": 20.9, "target": 21.5}
    with pytest.raises(ServiceValidationError, match="not linked"):
        await hass.services.async_call(DOMAIN, "set_room_demand", data, blocking=True)
    await link(hass, "room_thermostat", "0.24.0")
    await hass.services.async_call(DOMAIN, "set_room_demand", {**data, "frost": False}, blocking=True)
    d = runtime(hass, ufh).coordinator.demands["living_room"]
    assert d.demand is True and d.target == 21.5 and abs(d.at - dt_util.utcnow().timestamp()) < 5
    assert "living_room" in runtime(hass, ufh).store.heard


async def test_set_loop(hass, ufh, house):
    await hass.services.async_call(DOMAIN, "set_loop", {"loop": 1, "mode": "closed"}, blocking=True)
    await hass.async_block_till_done()
    assert house.relay(1) == "on"


async def test_set_loop_admin_only(hass, ufh, hass_read_only_user):
    from homeassistant.core import Context
    from homeassistant.exceptions import Unauthorized

    with pytest.raises(Unauthorized):
        await hass.services.async_call(DOMAIN, "set_loop", {"loop": 1, "mode": "closed"}, blocking=True,
                                       context=Context(user_id=hass_read_only_user.id))
