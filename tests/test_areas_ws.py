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
    st = saved["area_settings"]
    assert st[ids["Living Room"]]["order"] == [3, 2] and st[ids["Kitchen"]]["order"] == [3, 2]
    assert st[ids["Living Room"]]["floor_sensor"] == "sensor.living_floor"  # from the old room, kept by area
    assert set(st) == {ids["Bathroom"], ids["Living Room"], ids["Kitchen"], ids["Utility Room"], ids["Toilet"]}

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
    assert [r["id"] for r in l4["rooms"]] == [f"area:{ids['Utility Room']}", f"area:{ids['Toilet']}"]  # the follower mirrors Toilet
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


# ---- review fixes: nothing changes because a decider is briefly unknown -----------------------------

from datetime import timedelta  # noqa: E402

from pytest_homeassistant_custom_component.common import async_fire_time_changed  # noqa: E402

from custom_components.underfloor_heating.const import MIN_VERSIONS  # noqa: E402


async def advance(hass, freezer, minutes):
    for _ in range(int(minutes)):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()


def rt_room_floor(hass, runtime, room_id, name, area_ids):
    rt_room(hass, runtime, room_id, name, area_ids)
    entity_id = er.async_get(hass).async_get_entity_id("climate", "room_thermostat", room_id)
    state = hass.states.get(entity_id)
    hass.states.async_set(entity_id, state.state, {**state.attributes, "floor": True})
    return entity_id


async def test_room_thermostat_missing_at_restart_leaves_auto_loops_alone(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Kitchen")
    entity_id = rt_room_floor(hass, runtime, "rt_living", "Living room / kitchen", [ids["Kitchen"]])
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, 2: replace(cfg.loops[2], areas=[ids["Kitchen"]])})
    c.config_changed()
    await hass.async_block_till_done()
    await c.set_demand(Demand("rt_living", True, 20.0, 21.5, False, False, dt_util.utcnow().timestamp()))
    await c.set_loop(2, "auto")
    assert runtime.store.loops[2].mode == "auto" and runtime.store.loops[2].hold is None
    # Room Thermostat reloads: its entity is unavailable for a while.
    hass.states.async_set(entity_id, "unavailable", {"friendly_name": "Living room / kitchen"})
    await c.evaluate("test")
    assert runtime.store.loops[2].mode == "auto" and runtime.store.loops[2].hold is None
    # Home Assistant restarts and Underfloor heating starts before Room Thermostat.
    hass.states.async_remove(entity_id)
    await hass.config_entries.async_reload(ufh.entry_id)
    await hass.async_block_till_done()
    runtime = rt(hass, ufh)
    st = runtime.store.loops[2]
    assert st.mode == "auto" and st.hold is None and runtime.coordinator.controllable[2]
    rt_room_floor(hass, runtime, "rt_living", "Living room / kitchen", [ids["Kitchen"]])
    await runtime.coordinator.evaluate("test")
    assert runtime.store.loops[2].mode == "auto" and runtime.store.loops[2].hold is None


async def test_a_sensor_blip_never_makes_a_loop_manual(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Toilet")
    hass.states.async_set("sensor.toilet_temp", "20.0", {"device_class": "temperature"})
    cfg = runtime.store.config
    rules = {ids["Toilet"]: {"mode": "sensor", "sensor": "sensor.toilet_temp", "target": 21.0}}
    runtime.store.config = replace(cfg, loops={**cfg.loops, 4: replace(cfg.loops[4], areas=[ids["Toilet"]])}, area_rules=rules)
    c.config_changed()
    await hass.async_block_till_done()
    runtime.store.loops[4] = replace(runtime.store.loops[4], changed_at=0)
    await c.set_loop(4, "auto")
    assert runtime.store.loops[4].open is True
    hass.states.async_set("sensor.toilet_temp", "unavailable", {"device_class": "temperature"})
    await hass.async_block_till_done()
    st = runtime.store.loops[4]
    assert (st.mode, st.hold, st.open) == ("auto", None, True)
    assert c.demands[f"area:{ids['Toilet']}"].demand is True  # the last demand, for up to 90 min
    await advance(hass, freezer, 91)
    st = runtime.store.loops[4]
    assert (st.mode, st.hold, st.open) == ("auto", None, True) and runtime.coordinator.controllable[4]
    assert f"area:{ids['Toilet']}" not in c.demands and c.verdicts[4].rule == "keep"


async def test_a_reading_not_reported_for_90_min_counts_as_none(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Toilet")
    hass.states.async_set("sensor.toilet_temp", "20.0", {"device_class": "temperature"})
    cfg = runtime.store.config
    rules = {ids["Toilet"]: {"mode": "sensor", "sensor": "sensor.toilet_temp", "target": 21.0}}
    runtime.store.config = replace(cfg, loops={**cfg.loops, 4: replace(cfg.loops[4], areas=[ids["Toilet"]])}, area_rules=rules)
    c.config_changed()
    await hass.async_block_till_done()
    await c.set_loop(4, "auto")
    await advance(hass, freezer, 89)
    assert f"area:{ids['Toilet']}" in c.demands
    await advance(hass, freezer, 2)
    assert f"area:{ids['Toilet']}" not in c.demands and runtime.store.loops[4].mode == "auto"


async def test_demands_of_areas_no_longer_heated_are_dropped(hass, house, ufh):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Toilet")
    hass.states.async_set("sensor.toilet_temp", "20.0", {"device_class": "temperature"})
    cfg = runtime.store.config
    rules = {ids["Toilet"]: {"mode": "sensor", "sensor": "sensor.toilet_temp", "target": 21.0}}
    runtime.store.config = replace(cfg, loops={**cfg.loops, 4: replace(cfg.loops[4], areas=[ids["Toilet"]])}, area_rules=rules)
    await c.evaluate("test")
    assert f"area:{ids['Toilet']}" in c.demands
    runtime.store.config = replace(runtime.store.config, loops={**cfg.loops, 4: replace(cfg.loops[4], areas=[]),
                                                                5: replace(cfg.loops[5], areas=["x"])})
    await c.evaluate("test")
    assert not any(k.startswith("area:") for k in c.demands)


async def test_an_area_in_a_room_without_floor_heating_uses_its_rule(hass, house, ufh):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Kitchen")
    entity_id = rt_room_floor(hass, runtime, "rt_living", "Living", [ids["Kitchen"]])
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, 2: replace(cfg.loops[2], areas=[ids["Kitchen"]])},
                                   area_rules={ids["Kitchen"]: {"mode": "keep_warm"}})
    assert c.built().config.loops[2].rooms == ["rt_living"]
    state = hass.states.get(entity_id)
    hass.states.async_set(entity_id, state.state, {**state.attributes, "floor": False})
    assert c.built().config.loops[2].rooms == [f"area:{ids['Kitchen']}"]
    attrs = {k: v for k, v in state.attributes.items() if k != "floor"}
    hass.states.async_set(entity_id, state.state, attrs)  # an older Room Thermostat: no floor attribute
    assert c.built().config.loops[2].rooms == ["rt_living"]


async def test_room_thermostat_before_024_is_named_on_the_page(hass, ufh, hass_ws_client):
    assert MIN_VERSIONS["room_thermostat"] == "0.24.0"
    runtime = rt(hass, ufh)
    areas(hass, "Kitchen")
    runtime.store.links["room_thermostat"] = Link("rt-entry", "0.23.0")
    client = await hass_ws_client(hass)
    r = await ask(client, 1, "areas")
    assert r["rt_update"] is True
    runtime.store.links["room_thermostat"] = Link("rt-entry", "0.24.0")
    assert (await ask(client, 2, "areas"))["rt_update"] is False


# ---- second review -------------------------------------------------------------------------

from homeassistant.config_entries import ConfigEntryState  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

from custom_components.underfloor_heating.model import Room as _Room  # noqa: E402


def rt_loaded(hass):
    MockConfigEntry(domain="room_thermostat", state=ConfigEntryState.LOADED).add_to_hass(hass)


async def test_a_deleted_room_stops_deciding_after_two_passes(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Kitchen")
    rt_loaded(hass)
    entity_id = rt_room_floor(hass, runtime, "rt_living", "Living", [ids["Kitchen"]])
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, 2: replace(cfg.loops[2], areas=[ids["Kitchen"]])},
                                   area_rules={ids["Kitchen"]: {"mode": "keep_warm"}})
    await c.evaluate("test")
    assert "rt_living" in runtime.store.rt_areas
    hass.states.async_remove(entity_id)  # Room Thermostat deleted the room; its registry entry stays
    await c.evaluate("test")
    assert c.built().config.loops[2].rooms == ["rt_living"]  # one pass: maybe a reload
    freezer.tick(timedelta(seconds=61))
    await c.evaluate("test")
    assert "rt_living" not in runtime.store.rt_areas
    assert c.built().config.loops[2].rooms == [f"area:{ids['Kitchen']}"]  # its fallback rule decides now


async def test_a_room_is_kept_while_room_thermostat_is_not_loaded(hass, house, ufh):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Kitchen")
    entity_id = rt_room_floor(hass, runtime, "rt_living", "Living", [ids["Kitchen"]])
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, 2: replace(cfg.loops[2], areas=[ids["Kitchen"]])})
    await c.evaluate("test")
    hass.states.async_remove(entity_id)
    for _ in range(3):
        await c.evaluate("test")
    assert "rt_living" in runtime.store.rt_areas


async def test_a_partial_save_keeps_the_other_loops_on_their_old_rooms(hass, house, ufh, hass_ws_client):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Toilet", "Kitchen")
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, 2: replace(cfg.loops[2], rooms=["rt_living"])},
                                   rooms={"rt_living": _Room("rt_living", "Living", "rt", order=[2])})
    runtime.store.links["room_thermostat"] = Link("rt-entry", "0.24.0")
    await c.set_demand(Demand("rt_living", True, 20.0, 21.5, False, False, dt_util.utcnow().timestamp()))
    await c.set_loop(2, "auto")
    assert runtime.store.loops[2].mode == "auto" and runtime.store.loops[2].hold is None
    client = await hass_ws_client(hass)
    conf = await ask(client, 1, "settings/get")
    conf["loops"]["4"]["areas"] = [ids["Toilet"]]
    conf["area_rules"] = {ids["Toilet"]: {"mode": "keep_warm"}}
    await ask(client, 2, "settings/save", config=conf)
    await hass.async_block_till_done()
    await c.evaluate("test")
    st = runtime.store.loops[2]
    assert (st.mode, st.hold) == ("auto", None) and c.controllable[2]
    r = await ask(client, 3, "areas")
    assert r["suggested"] is not None and "4" not in [n for n, a in r["suggested"]["loops"].items() if a]


async def test_a_dead_sensor_still_rests_out_of_season_and_raises_a_problem(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Toilet")
    hass.states.async_set("sensor.toilet_temp", "20.0", {"device_class": "temperature"})
    cfg = runtime.store.config
    rules = {ids["Toilet"]: {"mode": "sensor", "sensor": "sensor.toilet_temp", "target": 21.0}}
    runtime.store.config = replace(cfg, loops={**cfg.loops, 4: replace(cfg.loops[4], areas=[ids["Toilet"]])}, area_rules=rules)
    c.config_changed()
    await hass.async_block_till_done()
    runtime.store.loops[4] = replace(runtime.store.loops[4], changed_at=0)
    await c.set_loop(4, "auto")
    assert runtime.store.loops[4].open is True
    hass.states.async_set("sensor.toilet_temp", "unavailable", {"device_class": "temperature"})
    await advance(hass, freezer, 121)
    assert c.verdicts[4].rule == "keep" and runtime.store.loops[4].mode == "auto"
    p = next(p for p in c.problems if p.key == "sensor_missing")
    assert "sensor.toilet_temp" in p.title and "2 h" in p.title
    runtime.store.config = replace(runtime.store.config, settings=replace(runtime.store.config.settings, season=False))
    await c.evaluate("test")
    assert c.verdicts[4].rule == "season"  # the dead sensor does not keep the loop out of its summer rest


async def test_saving_areas_with_an_older_room_thermostat_is_refused(hass, ufh, hass_ws_client):
    runtime = rt(hass, ufh)
    ids = areas(hass, "Toilet")
    runtime.store.links["room_thermostat"] = Link("rt-entry", "0.23.0")
    client = await hass_ws_client(hass)
    conf = await ask(client, 1, "settings/get")
    conf["loops"]["4"]["areas"] = [ids["Toilet"]]
    err = await fails(client, 2, "settings/save", config=conf)
    assert err["code"] == "invalid:loops" and "Update Room Thermostat to 0.24 first" in err["message"]


async def test_unlink_keeps_own_sensor_demands_and_map_is_refused_with_areas(hass, house, ufh, hass_ws_client):
    from custom_components.underfloor_heating.services import unlink

    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Toilet")
    hass.states.async_set("sensor.toilet_temp", "20.0", {"device_class": "temperature"})
    cfg = runtime.store.config
    rules = {ids["Toilet"]: {"mode": "sensor", "sensor": "sensor.toilet_temp", "target": 21.0}}
    runtime.store.config = replace(cfg, loops={**cfg.loops, 4: replace(cfg.loops[4], areas=[ids["Toilet"]])}, area_rules=rules)
    runtime.store.links["room_thermostat"] = Link("rt-entry", "0.24.0")
    await c.set_demand(Demand("rt_living", True, 20.0, 21.5, False, False, dt_util.utcnow().timestamp()))
    await unlink(runtime, "room_thermostat")
    assert "rt_living" not in c.demands and f"area:{ids['Toilet']}" in c.demands
    client = await hass_ws_client(hass)
    err = await fails(client, 1, "setup/map", n=2, rooms=["x"])
    assert "areas" in err["message"]
    state = hass.states.get(next(e.entity_id for e in er.async_get(hass).entities.values()
                                 if e.platform == "underfloor_heating" and e.unique_id.endswith("loop_4_valve")))
    assert state.attributes["rooms"] == [f"area:{ids['Toilet']}"] and state.attributes["room_names"] == ["Toilet"]


async def test_most_open_must_be_a_whole_number(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    conf = await ask(client, 1, "settings/get")
    conf["area_settings"] = {"x": {"order": [1, 2], "most_open": 1.5}}
    assert (await fails(client, 2, "settings/save", config=conf))["code"] == "invalid:area_settings.x.most_open"


async def test_a_deleted_room_needs_a_minute_too(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Kitchen")
    rt_loaded(hass)
    entity_id = rt_room_floor(hass, runtime, "rt_living", "Living", [ids["Kitchen"]])
    cfg = runtime.store.config
    runtime.store.config = replace(cfg, loops={**cfg.loops, 2: replace(cfg.loops[2], areas=[ids["Kitchen"]])})
    await c.evaluate("test")
    hass.states.async_remove(entity_id)
    for _ in range(5):
        await c.evaluate("test")  # many passes within seconds: not deleted yet
    assert "rt_living" in runtime.store.rt_areas
    freezer.tick(timedelta(seconds=61))
    await c.evaluate("test")
    assert "rt_living" not in runtime.store.rt_areas


async def test_a_manual_loop_without_a_reading_gets_a_plain_problem(hass, house, ufh, freezer):
    runtime = rt(hass, ufh)
    c = runtime.coordinator
    ids = areas(hass, "Toilet")
    hass.states.async_set("sensor.toilet_temp", "20.0", {"device_class": "temperature"})
    cfg = runtime.store.config
    rules = {ids["Toilet"]: {"mode": "sensor", "sensor": "sensor.toilet_temp", "target": 21.0}}
    runtime.store.config = replace(cfg, loops={**cfg.loops, 4: replace(cfg.loops[4], areas=[ids["Toilet"]])}, area_rules=rules)
    c.config_changed()
    await hass.async_block_till_done()
    await c.set_loop(4, "closed")  # held by hand
    hass.states.async_set("sensor.toilet_temp", "unavailable", {"device_class": "temperature"})
    await advance(hass, freezer, 121)
    p = next(p for p in c.problems if p.key == "sensor_missing")
    assert p.title == "No reading from sensor.toilet_temp for 2 h" and "kept as it is" not in p.detail
    assert "kept as it is" not in c.verdicts[4].reason


async def test_an_old_link_with_room_thermostat_updated_since_is_not_too_old(hass, ufh, hass_ws_client, monkeypatch):
    """The link records Room Thermostat's version when it was made (0.18 in a real house); what counts
    is the version installed now."""
    from custom_components.underfloor_heating import websocket as ws

    runtime = rt(hass, ufh)
    areas(hass, "Kitchen")
    runtime.store.links["room_thermostat"] = Link("rt-entry", "0.18.0")
    monkeypatch.setattr(ws, "installed_version", lambda hass, domain: "0.24.0")
    client = await hass_ws_client(hass)
    assert (await ask(client, 1, "areas"))["rt_update"] is False
    monkeypatch.setattr(ws, "installed_version", lambda hass, domain: None)  # not loaded: the link decides
    assert (await ask(client, 2, "areas"))["rt_update"] is True
