"""Who may call Underfloor heating, the Linked modules section, and a cancel that is not lost.

- set_room_demand / link / unlink: refused for a non-admin user, allowed for an admin and for
  calls with no user (other modules, automations).
- Settings · Linked modules: underfloor_heating/links; Unlink lets go only once the other has.
- The floor minimum's cancel is tried again until the boiler has it.
"""

import pytest
from homeassistant.core import Context, SupportsResponse
from homeassistant.exceptions import ServiceValidationError, Unauthorized

from custom_components.underfloor_heating.const import DOMAIN
from custom_components.underfloor_heating.decide import Guard
from custom_components.underfloor_heating.store import Link, UfhStore

DEMAND = {"room": "living_room", "demand": True, "temperature": 20.9, "target": 21.5}


def runtime(hass, entry):
    return hass.data[DOMAIN][entry.entry_id]


async def link(hass, domain="room_thermostat", version="0.24.5", entry_id="rt", context=None):
    return await hass.services.async_call(DOMAIN, "link", {"domain": domain, "entry_id": entry_id, "version": version},
                                          blocking=True, return_response=True, context=context)


async def demand(hass, context=None, **extra):
    await hass.services.async_call(DOMAIN, "set_room_demand", {**DEMAND, **extra}, blocking=True, context=context)


def heard(hass, entry):
    return "living_room" in runtime(hass, entry).coordinator.demands


# --- who may call ----------------------------------------------------------------------------------

async def test_set_room_demand_refuses_a_non_admin_user(hass, ufh, hass_read_only_user):
    await link(hass)
    with pytest.raises(Unauthorized):
        await demand(hass, context=Context(user_id=hass_read_only_user.id))
    await hass.async_block_till_done()
    assert not heard(hass, ufh)


async def test_set_room_demand_allows_an_admin_and_an_internal_call(hass, ufh, hass_admin_user):
    await link(hass)
    await demand(hass, context=Context(user_id=hass_admin_user.id))
    await demand(hass)
    await hass.async_block_till_done()
    assert heard(hass, ufh)


async def test_set_room_demand_still_needs_the_link(hass, ufh):
    with pytest.raises(ServiceValidationError, match="not linked"):
        await demand(hass)


async def test_link_and_unlink_refuse_a_non_admin_user(hass, ufh, hass_read_only_user, hass_admin_user):
    user = Context(user_id=hass_read_only_user.id)
    with pytest.raises(Unauthorized):
        await link(hass, context=user)
    await link(hass, context=Context(user_id=hass_admin_user.id))
    with pytest.raises(Unauthorized):
        await hass.services.async_call(DOMAIN, "unlink", {"domain": "room_thermostat"}, blocking=True,
                                       return_response=True, context=user)
    assert "room_thermostat" in runtime(hass, ufh).store.links


async def test_link_answers_without_a_key(hass, ufh):
    assert set(await link(hass)) == {"entry_id", "version"}
    assert not hass.services.has_service(DOMAIN, "rekey")


async def test_a_stored_link_key_is_dropped_on_load(hass, hass_storage):
    hass_storage[DOMAIN] = {"version": 1, "key": DOMAIN, "data": {"links": {
        "ebus_boiler": {"entry_id": "b", "version": "0.1.22", "link_key": "left-over"}}}}
    store = UfhStore(hass)
    await store.async_load()
    assert store.links == {"ebus_boiler": Link("b", "0.1.22")}


# --- the floor minimum's cancel ----------------------------------------------------------------------

def fake_boiler(hass, refuse_cancel):
    calls = []

    async def request(call):
        calls.append(("request", dict(call.data)))

    async def cancel(call):
        calls.append(("cancel", dict(call.data)))
        if refuse_cancel[0]:
            raise ServiceValidationError("busy")

    hass.services.async_register("ebus_boiler", "request_heat", request)
    hass.services.async_register("ebus_boiler", "cancel_heat", cancel)
    return calls


async def test_a_refused_cancel_is_tried_again_until_the_boiler_has_it(hass, house, ufh):
    refuse = [True]
    calls = fake_boiler(hass, refuse)
    rt_ = runtime(hass, ufh)
    rt_.store.links["ebus_boiler"] = Link("boiler-entry", "0.1.22")
    c = rt_.coordinator
    await c.evaluate("test")
    assert calls[-1][0] == "request"
    cut = Guard("cut", None)  # nothing wants the floor minimum now
    await c._ask_boiler(c._now(), cut)
    assert calls[-1][0] == "cancel" and c.request_at is not None  # refused: still believed asking
    await c._ask_boiler(c._now(), cut)
    assert [k for k, _ in calls].count("cancel") == 2
    refuse[0] = False
    await c._ask_boiler(c._now(), cut)
    assert c.request_at is None
    n = len(calls)
    await c._ask_boiler(c._now(), cut)
    assert len(calls) == n  # once the boiler has it, nothing more is sent


# --- Settings · Linked modules ---------------------------------------------------------------------

def installed(monkeypatch, **versions):
    from types import SimpleNamespace

    from custom_components.underfloor_heating import linked_modules

    async def custom(hass):
        return {d: SimpleNamespace(version=v) for d, v in versions.items()}

    monkeypatch.setattr(linked_modules, "async_get_custom_components", custom)


async def ws(hass, hass_ws_client, **msg):
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, **msg})
    return await client.receive_json()


async def links_section(hass, hass_ws_client):
    message = await ws(hass, hass_ws_client, type="underfloor_heating/links")
    assert message["success"], message
    return message["result"]


async def test_links_section_shows_what_came_from_each_module(hass, house, ufh, hass_ws_client, monkeypatch):
    installed(monkeypatch, room_thermostat="0.24.5", ebus_boiler="0.1.22")
    await link(hass)
    await demand(hass)
    await demand(hass, room="bedroom", demand=False)
    await hass.async_block_till_done()
    fake_boiler(hass, [False])
    runtime(hass, ufh).store.links["ebus_boiler"] = Link("boiler-entry", "0.1.22")
    await runtime(hass, ufh).coordinator.evaluate("test")
    result = await links_section(hass, hass_ws_client)
    assert result["self"] == DOMAIN and result["version"] == "0.5.7"
    rt, boiler = result["modules"]
    assert (rt["domain"], rt["state"], rt["version"], rt["needs"], rt["newer"]) == (
        "room_thermostat", "linked", "0.24.5", None, None)
    assert rt["facts"]["count"] == 1 and rt["facts"]["at"] is not None
    assert boiler["state"] == "linked" and boiler["facts"]["flow"] is not None and boiler["facts"]["at"] is not None


async def test_an_older_linked_room_thermostat_still_flows_and_says_what_updating_adds(hass, ufh, hass_ws_client,
                                                                                      monkeypatch):
    installed(monkeypatch, room_thermostat="0.23.0", ebus_boiler="0.1.22")
    runtime(hass, ufh).store.links["room_thermostat"] = Link("rt", "0.23.0")  # linked before 0.24
    rt, _boiler = (await links_section(hass, hass_ws_client))["modules"]
    assert (rt["state"], rt["needs"]) == ("linked", None)
    assert rt["newer"] == {"version": "0.24.0", "what": "rooms from Home Assistant areas"}


async def test_links_section_update_needed_and_missing(hass, ufh, hass_ws_client, monkeypatch):
    installed(monkeypatch, room_thermostat="0.23.0")
    rt, boiler = (await links_section(hass, hass_ws_client))["modules"]
    assert (rt["state"], rt["version"], rt["needs"]) == ("update", "0.23.0", "0.24.0")  # it cannot be linked
    assert (boiler["state"], boiler["facts"]) == ("missing", {"at": None, "flow": None})
    installed(monkeypatch, room_thermostat="0.21.0", ebus_boiler="0.1.22")
    runtime(hass, ufh).store.links["room_thermostat"] = Link("rt", "0.21.0")
    rt, boiler = (await links_section(hass, hass_ws_client))["modules"]
    assert (rt["state"], rt["needs"]) == ("update", "0.22.0")  # linked, but it has no floor link to send
    assert boiler["state"] == "none"


async def test_unlink_lets_go_only_once_the_other_module_has(hass, ufh, hass_ws_client):
    await link(hass)

    async def refuses(call):
        raise ServiceValidationError("busy")

    hass.services.async_register("room_thermostat", "unlink", refuses, supports_response=SupportsResponse.ONLY)
    message = await ws(hass, hass_ws_client, type="underfloor_heating/unlink", domain="room_thermostat")
    assert not message["success"] and "busy" in message["error"]["message"]
    assert "room_thermostat" in runtime(hass, ufh).store.links


async def test_unlink_after_the_other_module_let_go(hass, ufh, hass_ws_client):
    await link(hass)

    async def lets_go(call):
        return {}

    hass.services.async_register("room_thermostat", "unlink", lets_go, supports_response=SupportsResponse.ONLY)
    assert (await ws(hass, hass_ws_client, type="underfloor_heating/unlink", domain="room_thermostat"))["success"]
    assert "room_thermostat" not in runtime(hass, ufh).store.links
