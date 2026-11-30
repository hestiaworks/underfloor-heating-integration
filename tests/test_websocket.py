"""What the page asks for over the websocket."""

from dataclasses import replace
from datetime import timedelta

import pytest
from homeassistant.util import dt as dt_util

from custom_components.underfloor_heating.const import DOMAIN
from custom_components.underfloor_heating.stats import DayStats
from custom_components.underfloor_heating.store import Entry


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


async def test_subscribe_payload_shape(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "underfloor_heating/subscribe"})
    assert (await client.receive_json())["success"]
    p = (await client.receive_json())["event"]
    assert set(p) >= {"status", "season", "guard", "manifold", "pump", "problems", "loops", "boiler", "floor_minimum",
                      "links", "exercise", "setup", "rooms"}
    assert [l["n"] for l in p["loops"]] == [1, 2, 3, 4, 5, 6]
    loop2 = p["loops"][1]
    assert (loop2["valve"], loop2["mode"], loop2["controllable"]) == ("closed", "manual", False)
    assert p["manifold"]["supply"] == 38.0 and p["manifold"]["delta"] == 6.0
    assert p["boiler"] == {"linked": False}


def day(d, loop1, kwh):
    return DayStats(d, {1: loop1}, 60.0, kwh)


@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")  # a fixed day, far from midnight
async def test_history_range_and_compare(hass, ufh, hass_ws_client, freezer):
    runtime = rt(hass, ufh)
    today = dt_util.now().date()  # Home Assistant's day, not the test machine's
    for i in range(0, 14):
        d = (today - timedelta(days=i)).isoformat()
        runtime.store.days[d] = day(d, 120.0 if i < 7 else 60.0, 20.0 if i < 7 else 10.0)
    client = await hass_ws_client(hass)
    s, e = (today - timedelta(days=6)).isoformat(), today.isoformat()
    r = await ask(client, 1, "history", start=s, end=e, compare="previous")
    assert r["range"] == [s, e] and len(r["days"]) == 7
    assert r["base_range"] == [(today - timedelta(days=13)).isoformat(), (today - timedelta(days=7)).isoformat()]
    assert r["kpis"]["kwh_per_day"] == 20.0 and r["base_kpis"]["kwh_per_day"] == 10.0
    assert r["kpis"]["open_hours"]["1"] == 2.0
    r = await ask(client, 2, "history", start=e, end=s, compare="none")
    assert r["range"] == [s, e] and r["base_kpis"] is None
    await fails(client, 3, "history", start="28 Nov", end=e)


@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")  # a fixed day, far from midnight
async def test_history_timeline_from_the_log(hass, ufh, hass_ws_client, freezer):
    from homeassistant.util import dt as dt_util

    runtime = rt(hass, ufh)
    midnight = dt_util.start_of_local_day().timestamp()
    runtime.store.log = [Entry(midnight + 3600, "Loop 1 closed", "", "Underfloor", 1, False),
                         Entry(midnight + 7200, "Loop 1 opened", "", "Underfloor", 1, True)]
    client = await hass_ws_client(hass)
    today = dt_util.now().date().isoformat()  # Home Assistant's day, not the test machine's
    r = await ask(client, 1, "history", start=today, end=today)
    spans = r["timeline"]["1"]
    assert spans[0] == [midnight, midnight + 3600]
    assert spans[1][0] == midnight + 7200


@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")  # a fixed day, far from midnight
async def test_chart_step(hass, ufh, hass_ws_client, freezer):
    today = dt_util.now().date()
    client = await hass_ws_client(hass)
    r = await ask(client, 1, "chart", start=(today - timedelta(days=29)).isoformat(), end=today.isoformat())
    assert r["step"] == 15 and r["points"] == []


async def test_settings_validation(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    cfg["settings"]["guard_cut"] = 42
    err = await fails(client, 2, "settings/save", config=cfg)
    assert "cut-off" in err["message"]
    cfg["settings"]["guard_cut"] = 50
    cfg["loops"]["2"]["name"] = "Centre"
    saved = await ask(client, 3, "settings/save", config=cfg)
    assert saved["loops"]["2"]["name"] == "Centre"
    assert rt(hass, ufh).store.config.loops[2].name == "Centre"


async def test_isolate_and_restore(hass, ufh, house, hass_ws_client):
    client = await hass_ws_client(hass)
    await ask(client, 1, "setup/isolate", n=3)
    await hass.async_block_till_done()
    assert [house.relay(n) for n in range(1, 7)] == ["on", "on", "off", "on", "on", "on"]
    await ask(client, 2, "setup/restore")
    await hass.async_block_till_done()
    assert [house.relay(n) for n in range(1, 7)] == ["off", "on", "on", "on", "off", "off"]
    assert rt(hass, ufh).store.loops[3].hold is False


async def test_map_rooms(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    room = await ask(client, 1, "setup/room_add", name="Toilet", sensor="sensor.hall_temperature")
    assert room["id"] == "toilet"
    await ask(client, 2, "setup/room_add", name="Entryway")
    await ask(client, 3, "setup/map", n=5, rooms=["entryway", "toilet"], name="Hall/Study")
    cfg = rt(hass, ufh).store.config
    assert cfg.loops[5].rooms == ["entryway", "toilet"] and cfg.loops[5].name == "Hall/Study"
    assert cfg.rooms["toilet"].order == [5] and 5 in cfg.shared


async def test_calibration_stored_per_pump_speed(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    await ask(client, 1, "setup/calibrate", part="one", speed=1, lpm=1.2, loop=3)
    await ask(client, 2, "setup/calibrate", part="one", speed=0, lpm=0.3)
    await ask(client, 3, "setup/calibrate", part="all", speed=1, lpm=0.8)
    s = rt(hass, ufh).store.config.settings
    assert s.flow_one == {"1": 1.2, "0": 0.3} and s.flow_all == {"1": 0.8} and s.cal_loop == 3
    await fails(client, 4, "setup/calibrate", part="one", speed=4, lpm=1.0)


async def test_setup_pump_hold_switches_the_plug_and_restore_releases_it(hass, ufh, house, hass_ws_client):
    runtime = rt(hass, ufh)
    hass.states.async_set("switch.manifold_pump_plug", "on")
    runtime.store.config = replace(runtime.store.config,
                                   settings=replace(runtime.store.config.settings, pump_plug="switch.manifold_pump_plug"))
    client = await hass_ws_client(hass)
    await ask(client, 1, "setup/isolate", n=1)
    await ask(client, 2, "setup/pump", on=False)
    await hass.async_block_till_done()
    assert hass.states.get("switch.manifold_pump_plug").state == "off"
    await ask(client, 3, "setup/restore")
    assert runtime.coordinator.pump_hold is None


async def test_setup_progress_is_kept(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    await ask(client, 1, "setup/finished", step=1)
    await ask(client, 2, "setup/finished", step=3)
    await ask(client, 3, "setup/finished", step=1)
    assert rt(hass, ufh).store.setup["finished"] == [1, 3]
    await ask(client, 4, "setup/finished", step=3, done=False)
    assert rt(hass, ufh).store.setup["finished"] == [1]
    await ask(client, 5, "setup/finish")
    assert rt(hass, ufh).store.setup["finished"] == [1, 2, 3, 4]


async def test_measure_actuator(hass, ufh, hass_ws_client, freezer):
    client = await hass_ws_client(hass)
    await ask(client, 1, "setup/measure_start")
    freezer.tick(timedelta(seconds=190))
    r = await ask(client, 2, "setup/measure_done")
    assert r["seconds"] == 190
    s = rt(hass, ufh).store.config.settings
    assert s.actuator_s == 190 and s.pump_start_s == 190


async def test_link_calls_other_module(hass, ufh, hass_ws_client):
    from homeassistant.core import SupportsResponse

    calls = []

    async def other(call):
        calls.append(dict(call.data))
        return {"entry_id": "boiler-entry", "version": "0.1.6"}

    hass.services.async_register("ebus_boiler", "link", other, supports_response=SupportsResponse.ONLY)
    client = await hass_ws_client(hass)
    await ask(client, 1, "link", domain="ebus_boiler")
    assert calls == [{"domain": "underfloor_heating", "entry_id": ufh.entry_id, "version": "0.4.3"}]
    assert rt(hass, ufh).store.links["ebus_boiler"].entry_id == "boiler-entry"


async def test_panel_registered(hass, ufh):
    from homeassistant.components.frontend import DATA_PANELS

    panel = hass.data[DATA_PANELS]["underfloor-heating"]
    assert panel.component_name == "underfloor-heating-page" and panel.require_admin


async def test_open_all_for_calibration(hass, ufh, house, hass_ws_client):
    client = await hass_ws_client(hass)
    await ask(client, 1, "setup/open_all")
    await hass.async_block_till_done()
    assert [house.relay(n) for n in range(1, 7)] == ["off"] * 6
    await ask(client, 2, "setup/restore")
    await hass.async_block_till_done()
    assert [house.relay(n) for n in range(1, 7)] == ["off", "on", "on", "on", "off", "off"]


async def test_settings_save_maps_rooms_like_setup(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    await ask(client, 1, "setup/room_add", name="Hall")
    await ask(client, 2, "setup/room_add", name="Study")
    cfg = await ask(client, 3, "settings/get")
    cfg["loops"]["5"]["rooms"] = ["hall", "study"]
    cfg["loops"]["6"]["rooms"] = ["study"]
    saved = await ask(client, 4, "settings/save", config=cfg)
    assert saved["rooms"]["study"]["order"] == [5, 6] and saved["rooms"]["hall"]["order"] == [5]
    assert "5" in saved["shared"] and "6" not in saved["shared"]
    cfg = saved
    cfg["loops"]["1"]["rooms"] = ["nowhere"]
    err = await fails(client, 5, "settings/save", config=cfg)
    assert "nowhere" in err["message"]


async def test_floor_margin_validated(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    cfg["settings"]["floor_margin"] = 12
    err = await fails(client, 2, "settings/save", config=cfg)
    assert "margin" in err["message"].lower()
    cfg["settings"]["floor_margin"] = 3
    saved = await ask(client, 3, "settings/save", config=cfg)
    assert saved["settings"]["floor_margin"] == 3


async def test_payload_says_what_the_floor_asks_and_why(hass, ufh, hass_ws_client):
    runtime = rt(hass, ufh)
    runtime.store.ask = {"levels": [{"asked": 42, "supply": 36.4, "hours": 9.0}],
                         "decision": {"flow": 42, "state": "collecting", "chosen": None, "best": 36.4},
                         "computed_at": 1.0, "start": 0.0}
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "underfloor_heating/subscribe"})
    assert (await client.receive_json())["success"]
    ask = (await client.receive_json())["event"]["ask"]
    assert ask["mode"] == "auto" and ask["flow"] == 42 and ask["state"] == "collecting"
    assert ask["levels"] == [{"asked": 42, "supply": 36.4, "hours": 9.0}]
    assert ask["check"] is None and ask["days"] == 3 and ask["max"] == 55


async def test_check_start_and_stop(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    await ask(client, 1, "ask/check", start=True)
    assert rt(hass, ufh).coordinator.ask_check["plan"] == [39, 40, 42, 44, 46]
    await ask(client, 2, "ask/check", start=False)
    assert rt(hass, ufh).coordinator.ask_check is None


async def test_ask_chart_has_supply_return_and_asked(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    r = await ask(client, 1, "ask/chart", hours=24)
    assert r["step"] == 1 and r["points"] == [] and r["end"] - r["start"] == 24 * 3600
    await fails(client, 2, "ask/chart", hours=5)


async def test_ask_settings_validated(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    for i, (field, bad, word) in enumerate((("ask_mode", "guess", "Automatic"), ("ask_days", 0, "days"),
                                            ("ask_max", 38, "ceiling"), ("ask_fixed", 99, "fixed"))):
        broken = {**cfg, "settings": {**cfg["settings"], field: bad, **({"ask_mode": "fixed"} if field == "ask_fixed" else {})}}
        err = await fails(client, 2 + i, "settings/save", config=broken)
        assert word.lower() in err["message"].lower(), err


async def test_changing_the_mixing_valve_starts_the_data_afresh(hass, ufh, hass_ws_client):
    runtime = rt(hass, ufh)
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    await ask(client, 2, "settings/save", config={**cfg, "settings": {**cfg["settings"], "ask_days": 5}})
    assert not runtime.store.ask.get("since")
    await ask(client, 3, "settings/save", config={**cfg, "settings": {**cfg["settings"], "mixing": 36,
                                                                    "guard_warn": 41, "guard_cut": 46}})
    assert runtime.store.ask["since"] > 0


async def test_stale_fixed_value_does_not_block_automatic(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    st = {**cfg["settings"], "ask_mode": "auto", "ask_fixed": 30}
    await ask(client, 2, "settings/save", config={**cfg, "settings": st})


async def test_a_refused_save_names_the_field(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    err = await fails(client, 2, "settings/save", config={**cfg, "settings": {**cfg["settings"], "ask_days": 12}})
    assert err["code"] == "invalid:settings.ask_days" and err["message"] == "Use data from the last 1–10 days"
    cfg["loops"]["3"]["relay"] = "nonsense"
    err = await fails(client, 3, "settings/save", config=cfg)
    assert err["code"] == "invalid:loops.3.relay"
