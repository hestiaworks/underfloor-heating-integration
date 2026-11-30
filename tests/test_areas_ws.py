"""Areas over the websocket and in the running manifold: nothing changes until the owner saves."""

from dataclasses import replace

from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.underfloor_heating.const import DOMAIN
from custom_components.underfloor_heating.decide import Demand
from custom_components.underfloor_heating.model import Room
from custom_components.underfloor_heating.store import Link


def rt(hass, entry):
    return hass.data[DOMAIN][entry.entry_id]


async def ask(client, mid, type_, **data):
    await client.send_json({"id": mid, "type": f"underfloor_heating/{type_}", **data})
    message = await client.receive_json()
    assert message["success"], message
    return message["result"]


async def fails(client, mid, type_, **data):
    await client.send_json({"id": mid, "type": f"underfloor_heating/{type_}", **data})
    message = await client.receive_json()
    assert not message["success"], message
    return message["error"]


def areas(hass, *names):
    reg = ar.async_get(hass)
    return {n: reg.async_create(n).id for n in names}


def rt_room(hass, runtime, room_id, name, area_ids):
    """A Room Thermostat climate entity, as Room Thermostat 0.24 publishes it, and the link."""
    entry = er.async_get(hass).async_get_or_create("climate", "room_thermostat", room_id, suggested_object_id=room_id)
    hass.states.async_set(entry.entity_id, "heat", {"friendly_name": name, "room_id": room_id, "areas": list(area_ids),
                                                    "current_temperature": 20.0, "temperature": 21.0})
    runtime.store.links["room_thermostat"] = Link("rt-entry", "0.24.0")


def legacy(runtime):
    """Today's house: the living room on loops 2 and 3, a bathroom room known only here on loop 1."""
    cfg = runtime.store.config
    loops = {**cfg.loops, 1: replace(cfg.loops[1], rooms=["bathroom"]), 2: replace(cfg.loops[2], rooms=["rt_living"]),
             3: replace(cfg.loops[3], rooms=["rt_living"])}
    runtime.store.config = replace(cfg, loops=loops, rooms={
        "rt_living": Room("rt_living", "Living Room Thermostat", "rt", floor_sensor="sensor.living_floor", order=[3, 2]),
        "bathroom": Room("bathroom", "Bathroom", "local", sensor="sensor.bath_temp", order=[1]),
        "super": Room("super", "super room", "local")})


async def test_areas_lists_home_assistant_areas_and_suggests_until_saved(hass, ufh, hass_ws_client):
    runtime = rt(hass, ufh)
    ids = areas(hass, "Living Room", "Kitchen", "Bathroom", "Toilet")
    rt_room(hass, runtime, "rt_living", "Living Room Thermostat", [ids["Living Room"], ids["Kitchen"]])
    legacy(runtime)
    client = await hass_ws_client(hass)
    r = await ask(client, 1, "areas")
    by = {a["name"]: a for a in r["areas"]}
    assert by["Kitchen"]["room"] == {"id": "rt_living", "name": "Living Room Thermostat"}
    assert by["Toilet"]["room"] is None
    sug = r["suggested"]
    assert sug["loops"]["1"] == [ids["Bathroom"]] and sug["loops"]["2"] == [ids["Living Room"], ids["Kitchen"]]
    assert sug["rules"][ids["Bathroom"]] == {"mode": "sensor", "sensor": "sensor.bath_temp", "target": 21.0}
    assert [u["id"] for u in sug["unmatched"]] == ["super"]
    # Suggestions are never stored by asking for them.
    assert all(not loop.areas for loop in runtime.store.config.loops.values())


async def test_saving_areas_switches_to_deciders_keeps_old_rooms_and_floor_settings(hass, ufh, hass_ws_client):
    runtime = rt(hass, ufh)
    ids = areas(hass, "Living Room", "Kitchen", "Bathroom", "Toilet", "Utility Room")
    rt_room(hass, runtime, "rt_living", "Living Room Thermostat", [ids["Living Room"], ids["Kitchen"]])
    legacy(runtime)
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    cfg["loops"]["1"]["areas"] = [ids["Bathroom"]]
    cfg["loops"]["2"]["areas"] = [ids["Living Room"]]
    cfg["loops"]["3"]["areas"] = [ids["Kitchen"]]
    cfg["loops"]["4"]["areas"] = [ids["Utility Room"], ids["Toilet"]]
    cfg["area_rules"] = {ids["Bathroom"]: {"mode": "keep_warm"},
                         ids["Utility Room"]: {"mode": "follow", "follow_area": ids["Toilet"]},
                         ids["Toilet"]: {"mode": "sensor", "sensor": "sensor.toilet_temp"}}
    saved = await ask(client, 2, "settings/save", config=cfg)
    assert saved["loops"]["2"]["rooms"] == ["rt_living"] and "super" in saved["rooms"]  # the old list, kept
    assert saved["area_rooms"]["rt_living"]["order"] == [3, 2]
    assert saved["area_rooms"]["rt_living"]["floor_sensor"] == "sensor.living_floor"
    assert set(saved["area_rooms"]) == {"rt_living", f"area:{ids['Bathroom']}", f"area:{ids['Toilet']}"}

    await client.send_json({"id": 3, "type": "underfloor_heating/subscribe"})
    assert (await client.receive_json())["success"]
    p = (await client.receive_json())["event"]
    assert p["area_mode"] is True
    l1, l2, l4 = p["loops"][0], p["loops"][1], p["loops"][3]
    assert l2["areas"] == [{"id": ids["Living Room"], "name": "Living Room",
                            "decided_by": {"kind": "rt", "room_id": "rt_living", "name": "Living Room Thermostat"}}]
    assert l1["areas"][0]["decided_by"] == {"kind": "keep_warm", "name": "Bathroom"}
    assert l4["areas"][0]["decided_by"] == {"kind": "follow", "name": "Toilet", "follow_area": ids["Toilet"],
                                            "sensor": "sensor.toilet_temp", "follows": "sensor"}
    assert [r["id"] for r in l4["rooms"]] == [f"area:{ids['Toilet']}"]
    assert "super" not in {r["id"] for r in p["rooms"]}  # old local rooms are gone from the page
    assert p["loops"][4]["areas"] == []
    assert (await ask(client, 4, "areas"))["suggested"] is None


async def test_save_refuses_unknown_areas_and_broken_rules_by_field(hass, ufh, hass_ws_client):
    ids = areas(hass, "Toilet", "Entryway")
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    cfg["loops"]["4"]["areas"] = ["nowhere"]
    assert (await fails(client, 2, "settings/save", config=cfg))["code"] == "invalid:loops.4.areas"
    cfg["loops"]["4"]["areas"] = [ids["Toilet"]]
    cfg["area_rules"] = {ids["Toilet"]: {"mode": "sensor"}}
    assert (await fails(client, 3, "settings/save", config=cfg))["code"] == f"invalid:area_rules.{ids['Toilet']}.sensor"
    cfg["area_rules"] = {ids["Toilet"]: {"mode": "follow", "follow_area": ids["Entryway"]},
                         ids["Entryway"]: {"mode": "follow", "follow_area": ids["Toilet"]}}
    err = await fails(client, 4, "settings/save", config=cfg)
    assert err["code"] == f"invalid:area_rules.{ids['Toilet']}.follow_area" and "circle" in err["message"]
    cfg["area_rules"] = {}
    saved = await ask(client, 5, "settings/save", config=cfg)  # an area nothing decides yet: allowed, set by hand
    assert saved["loops"]["4"]["areas"] == [ids["Toilet"]]


async def test_nothing_moves_until_areas_are_saved_then_keep_warm_is_held_until_auto(hass, house, ufh, hass_ws_client):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Bathroom")
    legacy(runtime)
    c.config_changed()
    await hass.async_block_till_done()
    before = dict(runtime.store.loops)
    await c.evaluate("test")
    assert not c.controllable[1] and house.calls == []  # unsaved: as today, loop 1 set by hand
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    cfg["loops"]["1"]["areas"] = [ids["Bathroom"]]
    cfg["area_rules"] = {ids["Bathroom"]: {"mode": "keep_warm"}}
    await ask(client, 2, "settings/save", config=cfg)
    await hass.async_block_till_done()
    await c.evaluate("test")
    st = runtime.store.loops[1]
    assert c.controllable[1] and st.mode == "auto" and st.hold == before[1].open  # held where it was
    assert house.calls == []
    await c.set_loop(1, "auto")
    await hass.async_block_till_done()
    assert runtime.store.loops[1].open is True and house.relay(1) == "off"  # normally open: relay off = open
    assert c.verdicts[1].reason == "Bathroom kept warm all season"


async def test_room_thermostat_demand_drives_a_loop_by_area(hass, house, ufh):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Kitchen")
    rt_room(hass, runtime, "rt_living", "Living room / kitchen", [ids["Kitchen"]])
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, 2: replace(cfg.loops[2], areas=[ids["Kitchen"]])})
    c.config_changed()
    await hass.async_block_till_done()
    await c.set_demand(Demand("rt_living", True, 20.0, 21.5, False, False, dt_util.utcnow().timestamp()))
    assert c.controllable[2] and not c.controllable[3]
    runtime.store.loops[2] = replace(runtime.store.loops[2], changed_at=0)  # past its minimum closed time
    await c.set_loop(2, "auto")
    assert runtime.store.loops[2].open is True and "Living room / kitchen" in c.verdicts[2].reason


async def test_an_area_on_its_own_sensor_opens_its_loop_below_target(hass, house, ufh, hass_ws_client):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Toilet")
    hass.states.async_set("sensor.toilet_temp", "unavailable", {"device_class": "temperature"})
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    cfg["loops"]["4"]["areas"] = [ids["Toilet"]]
    cfg["area_rules"] = {ids["Toilet"]: {"mode": "sensor", "sensor": "sensor.toilet_temp", "target": 21.0}}
    saved = await ask(client, 2, "settings/save", config=cfg)
    assert saved["area_rules"][ids["Toilet"]]["target"] == 21.0
    cfg["area_rules"][ids["Toilet"]]["target"] = 35
    assert (await fails(client, 3, "settings/save", config=cfg))["code"] == f"invalid:area_rules.{ids['Toilet']}.target"
    await hass.async_block_till_done()
    await c.evaluate("test")
    assert not c.controllable[4] and house.calls == []  # no reading: the loop stays as it is
    rid = f"area:{ids['Toilet']}"
    hass.states.async_set("sensor.toilet_temp", "20.5", {"device_class": "temperature"})
    await hass.async_block_till_done()
    assert c.controllable[4] and runtime.store.loops[4].hold is not None  # held until Auto
    runtime.store.loops[4] = replace(runtime.store.loops[4], changed_at=0)
    await c.set_loop(4, "auto")
    assert runtime.store.loops[4].open is True and "Toilet" in c.verdicts[4].reason
    hass.states.async_set("sensor.toilet_temp", "21.2", {"device_class": "temperature"})
    await hass.async_block_till_done()
    assert c.demands[rid].demand is True  # inside the band: still on
    hass.states.async_set("sensor.toilet_temp", "21.3", {"device_class": "temperature"})
    await hass.async_block_till_done()
    assert c.demands[rid].demand is False and c.verdicts[4].rule == "room"
