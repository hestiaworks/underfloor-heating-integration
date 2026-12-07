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
    assert loop2["always_open"] is False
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
    assert calls == [{"domain": "underfloor_heating", "entry_id": ufh.entry_id, "version": "0.6.3"}]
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
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "underfloor_heating/subscribe"})
    assert (await client.receive_json())["success"]
    ask = (await client.receive_json())["event"]["ask"]
    assert ask["mode"] == "adaptive" and ask["flow"] == 46
    ad = ask["adaptive"]
    assert ad["want"] == 35 and ad["close"] == 0.5 and ad["low"] == 41 and ad["high"] == 55
    assert ad["steps"][0]["kind"] == "start"


async def test_the_check_command_is_gone(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "underfloor_heating/ask/check", "start": True})
    assert (await client.receive_json())["success"] is False


async def test_ask_chart_has_supply_return_and_asked(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    r = await ask(client, 1, "ask/chart", hours=24)
    assert r["step"] == 1 and r["points"] == [] and r["end"] - r["start"] == 24 * 3600
    await fails(client, 2, "ask/chart", hours=5)


async def test_ask_settings_validated(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    cases = (("ask_mode", "guess", "Adaptive"), ("ask_max", 38, "more than"), ("ask_fixed", 99, "fixed"),
             ("ask_want", 45, "wanted"), ("ask_min", 60, "less than"), ("ask_start", 30, "start at"),
             ("ask_step", 0, "step"), ("ask_check_s", 60, "check every"), ("ask_down_checks", 0, "step down after"),
             ("ask_down_checks", 7, "step down after"), ("ask_down_checks", 2.5, "step down after"),
             ("ask_down_checks", True, "step down after"), ("ask_close", True, "close enough"))
    for i, (field, bad, word) in enumerate(cases):
        broken = {**cfg, "settings": {**cfg["settings"], field: bad, **({"ask_mode": "fixed"} if field == "ask_fixed" else {})}}
        err = await fails(client, 2 + i, "settings/save", config=broken)
        assert word.lower() in err["message"].lower(), err
        assert err["code"] == f"invalid:settings.{field}"


async def test_an_old_store_on_automatic_becomes_adaptive_from_its_own_valve():
    from custom_components.underfloor_heating.model import Config
    cfg = Config.from_dict({"settings": {"ask_mode": "auto", "ask_days": 3, "mixing": 32, "ask_max": 45}})
    s = cfg.settings
    assert (s.ask_mode, s.ask_want, s.ask_start, s.ask_min, s.ask_max) == ("adaptive", 29, 40, 35, 45)
    assert (s.ask_close, s.ask_step, s.ask_check_s, s.ask_down_checks) == (0.5, 2, 1200, 2)


async def test_an_old_store_with_the_removed_adaptive_settings_still_loads():
    """0.7.0 dropped Try lower every and A step up must add at least."""
    from custom_components.underfloor_heating.model import Config
    s = Config.from_dict({"settings": {"ask_lower_s": 7200, "ask_gain": 0.3, "mixing": 32}}).settings
    assert s.ask_down_checks == 2 and not hasattr(s, "ask_gain") and not hasattr(s, "ask_lower_s")


async def test_step_down_after_saves(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    await ask(client, 2, "settings/save", config={**cfg, "settings": {**cfg["settings"], "ask_down_checks": 3}})
    assert (await ask(client, 3, "settings/get"))["settings"]["ask_down_checks"] == 3


async def test_stale_fixed_value_does_not_block_automatic(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    st = {**cfg["settings"], "ask_mode": "adaptive", "ask_fixed": 30}
    await ask(client, 2, "settings/save", config={**cfg, "settings": st})


async def test_a_refused_save_names_the_field(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    err = await fails(client, 2, "settings/save", config={**cfg, "settings": {**cfg["settings"], "ask_step": 12}})
    assert err["code"] == "invalid:settings.ask_step" and err["message"] == "Step must be 0.5–10 °C"
    cfg["loops"]["3"]["relay"] = "nonsense"
    err = await fails(client, 3, "settings/save", config=cfg)
    assert err["code"] == "invalid:loops.3.relay"


# ---- 0.4.4: every chart on the Chart kit — rolling 24 h, presets and a comparison window ----------

@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")
async def test_history_presets_by_span(hass, ufh, hass_ws_client, freezer):
    today = dt_util.now().date()
    now = dt_util.now().timestamp()
    client = await hass_ws_client(hass)
    r = await ask(client, 1, "history", span="7d", compare="none")
    assert r["range"] == [(today - timedelta(days=6)).isoformat(), today.isoformat()]
    r = await ask(client, 2, "history", span="30d", compare="none")
    assert r["range"][0] == (today - timedelta(days=29)).isoformat()
    # 24 h rolls: the last day up to now, over the days it touches.
    r = await ask(client, 3, "history", span="24h", compare="none")
    assert r["end_t"] == pytest.approx(now, abs=60) and r["end_t"] - r["start_t"] == pytest.approx(86400, abs=60)
    assert r["range"] == [(today - timedelta(days=1)).isoformat(), today.isoformat()]
    await fails(client, 4, "history")  # neither a span nor days
    await fails(client, 5, "history", span="90d")


@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")
async def test_history_compare_returns_the_earlier_days_and_timeline(hass, ufh, hass_ws_client, freezer):
    runtime = rt(hass, ufh)
    today = dt_util.now().date()
    for i in range(0, 14):
        d = (today - timedelta(days=i)).isoformat()
        runtime.store.days[d] = day(d, 120.0 if i < 7 else 60.0, 20.0 if i < 7 else 10.0 + i)
    ly = (today - timedelta(days=364)).isoformat()
    runtime.store.days[ly] = day(ly, 30.0, 5.0)
    midnight = dt_util.start_of_local_day().timestamp()
    runtime.store.log = [Entry(midnight - 7 * 86400 + 3600, "Loop 1 opened", "", "Underfloor", 1, True),
                         Entry(midnight - 7 * 86400 + 7200, "Loop 1 closed", "", "Underfloor", 1, False)]
    client = await hass_ws_client(hass)
    s, e = (today - timedelta(days=6)).isoformat(), today.isoformat()
    r = await ask(client, 1, "history", start=s, end=e, compare="previous")
    # The earlier days in order, one for one with this period's, for "was" values and faint bars.
    assert [d["date"] for d in r["base_days"]] == [(today - timedelta(days=13 - i)).isoformat() for i in range(7)]
    assert r["base_days"][0]["kwh"] == 23.0
    assert r["start_t"] - r["base_start_t"] == pytest.approx(7 * 86400, abs=3600)
    assert r["base_end_t"] - r["base_start_t"] == pytest.approx(r["end_t"] - r["start_t"])
    assert r["base_timeline"]["1"] == [[midnight - 7 * 86400 + 3600, midnight - 7 * 86400 + 7200]]
    r = await ask(client, 2, "history", start=e, end=e, compare="last_year")
    assert r["compare"] == "last_year" and r["base_range"] == [ly, ly]
    assert r["base_kpis"]["kwh_per_day"] == 5.0 and r["base_days"][0]["date"] == ly
    r = await ask(client, 3, "history", start=e, end=e, compare="none")
    assert r["base_days"] == [] and r["base_timeline"] is None


@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")
async def test_chart_compare_window(hass, ufh, hass_ws_client, freezer):
    today = dt_util.now().date()
    client = await hass_ws_client(hass)
    s = (today - timedelta(days=6)).isoformat()
    r = await ask(client, 1, "chart", start=s, end=today.isoformat(), compare="previous")
    c = r["compare"]
    assert c["kind"] == "previous" and c["step"] == r["step"]
    assert r["start"] - c["start"] == pytest.approx(7 * 86400, abs=3600)
    assert c["end"] - c["start"] == pytest.approx(r["end"] - r["start"])
    r = await ask(client, 2, "chart", span="24h", compare="last_year")
    assert r["end"] - r["start"] == pytest.approx(86400, abs=60) and r["step"] == 1
    assert r["start"] - r["compare"]["start"] == 364 * 86400
    r = await ask(client, 3, "chart", span="7d")
    assert r["compare"] is None and r["step"] == 5
    await fails(client, 4, "chart", span="24h", compare="custom")


async def test_ask_chart_custom_days_and_compare(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    r = await ask(client, 1, "ask/chart", hours=6, compare="previous")
    assert r["end"] - r["start"] == 6 * 3600 and r["start"] - r["compare"]["start"] == 6 * 3600
    today = dt_util.now().date()
    r = await ask(client, 2, "ask/chart", start=(today - timedelta(days=2)).isoformat(), end=today.isoformat(),
                  compare="last_year")
    assert r["start"] == dt_util.start_of_local_day(today - timedelta(days=2)).timestamp()
    assert r["start"] - r["compare"]["start"] == pytest.approx(364 * 86400, abs=3600)
    await fails(client, 3, "ask/chart")  # neither hours nor days


@pytest.mark.recorder
async def test_chart_compare_points_line_up_with_this_periods_buckets(hass, house, freezer):
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

    from custom_components.underfloor_heating.history import chart_for_period
    from custom_components.underfloor_heating.websocket import compare_window

    entry = MockConfigEntry(domain=DOMAIN, title="Underfloor heating", unique_id=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    supply = "sensor.under_floor_heating_temperature_supply"
    start = dt_util.now().replace(second=0, microsecond=0)
    hass.states.async_set(supply, "30.0")
    await async_wait_recording_done(hass)
    freezer.tick(timedelta(hours=2))
    hass.states.async_set(supply, "35.0")
    await async_wait_recording_done(hass)
    freezer.tick(timedelta(hours=2))
    hass.states.async_set(supply, "35.0", {"x": 1})
    await async_wait_recording_done(hass)
    end = start + timedelta(hours=4)
    mid = start + timedelta(hours=2)
    # This period: the last two hours; the previous: the two before, on the same buckets.
    c_start, c_end = compare_window("previous", mid, end)
    assert (c_start, c_end) == (start, mid)
    now_pts, step = await chart_for_period(hass, {"sup": supply}, mid, end)
    was_pts, c_step = await chart_for_period(hass, {"sup": supply}, c_start, c_end)
    shift = (mid - c_start).total_seconds()
    assert step == c_step == 1
    assert {round(p["t"] + shift) for p in was_pts} <= {round(p["t"]) for p in now_pts}
    assert was_pts[5]["sup"] == 30.0 and now_pts[5]["sup"] == 35.0
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")
async def test_history_24h_compare_uses_the_days_the_earlier_24_hours_touch(hass, ufh, hass_ws_client, freezer):
    today = dt_util.now().date()
    client = await hass_ws_client(hass)
    r = await ask(client, 1, "history", span="24h", compare="previous")
    assert r["base_range"] == [(today - timedelta(days=2)).isoformat(), (today - timedelta(days=1)).isoformat()]
    assert r["start_t"] - r["base_start_t"] == pytest.approx(86400)
    r = await ask(client, 2, "history", span="24h", compare="last_year")
    assert r["base_range"][1] == (today - timedelta(days=364)).isoformat()


# ---- 0.5.3: one period picker everywhere — windows in seconds and a custom comparison on every chart --

@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")
async def test_history_and_charts_take_a_window_in_seconds(hass, ufh, hass_ws_client, freezer):
    """‹ on Last 24 h or Last 6 h: the hours before, asked as moments."""
    today = dt_util.now().date()
    now = dt_util.now().timestamp()
    client = await hass_ws_client(hass)
    a, b = now - 30 * 3600, now - 24 * 3600
    r = await ask(client, 1, "history", start=a, end=b, compare="previous")
    assert (r["start_t"], r["end_t"]) == (a, b)
    assert r["range"] == [dt_util.as_local(dt_util.utc_from_timestamp(a)).date().isoformat(),
                          dt_util.as_local(dt_util.utc_from_timestamp(b)).date().isoformat()]
    assert r["start_t"] - r["base_start_t"] == pytest.approx(6 * 3600)
    r = await ask(client, 2, "chart", start=a, end=b, compare="previous")
    assert (r["start"], r["end"]) == (a, b) and r["step"] == 1
    assert r["start"] - r["compare"]["start"] == pytest.approx(6 * 3600)
    r = await ask(client, 3, "ask/chart", start=a, end=b, compare="last_year")
    assert (r["start"], r["end"]) == (a, b)
    assert r["start"] - r["compare"]["start"] == pytest.approx(364 * 86400)
    # Both moments or both days; a window that ends before it starts is refused.
    await fails(client, 4, "chart", start=a, end=today.isoformat())
    await fails(client, 5, "ask/chart", start=b, end=a)
    await fails(client, 6, "history", start=now + 3600, end=now + 7200)


@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")
async def test_charts_compare_with_a_custom_range(hass, ufh, hass_ws_client, freezer):
    today = dt_util.now().date()
    client = await hass_ws_client(hass)
    s = (today - timedelta(days=2)).isoformat()
    cs, ce = (today - timedelta(days=20)).isoformat(), (today - timedelta(days=15)).isoformat()
    # Whole days: from the first day picked, as long as this period (as History's custom).
    for n, kind in enumerate(("chart", "ask/chart"), 1):
        r = await ask(client, n, kind, start=s, end=today.isoformat(), compare="custom", compare_start=cs, compare_end=ce)
        c = r["compare"]
        assert c["kind"] == "custom" and c["start"] == dt_util.start_of_local_day(today - timedelta(days=20)).timestamp()
        assert c["end"] - c["start"] == pytest.approx(r["end"] - r["start"])
    await fails(client, 3, "chart", start=s, end=today.isoformat(), compare="custom")


@pytest.mark.freeze_time("2026-11-18 18:00:00+00:00")
async def test_hours_compare_with_the_same_hours_on_a_day_picked(hass, ufh, hass_ws_client, freezer):
    today = dt_util.now().date()
    picked = (today - timedelta(days=5)).isoformat()
    client = await hass_ws_client(hass)
    r = await ask(client, 1, "ask/chart", hours=6, compare="custom", compare_start=picked, compare_end=picked)
    assert r["compare"]["kind"] == "custom" and r["start"] - r["compare"]["start"] == pytest.approx(5 * 86400)
    r = await ask(client, 2, "chart", span="24h", compare="custom", compare_start=picked, compare_end=picked)
    assert r["start"] - r["compare"]["start"] == pytest.approx(5 * 86400)
    r = await ask(client, 3, "history", span="24h", compare="custom", compare_start=picked, compare_end=picked)
    assert r["start_t"] - r["base_start_t"] == pytest.approx(5 * 86400)
    assert r["base_end_t"] - r["base_start_t"] == pytest.approx(r["end_t"] - r["start_t"])
    assert r["base_range"] == [(today - timedelta(days=6)).isoformat(), picked]
    # The day these hours end on is not an earlier one.
    await fails(client, 4, "ask/chart", hours=6, compare="custom", compare_start=today.isoformat(), compare_end=today.isoformat())
    await fails(client, 5, "chart", span="24h", compare="custom")


async def test_always_open_is_saved_and_checked(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    cfg["loops"]["6"]["always_open"] = "yes"
    err = await fails(client, 2, "settings/save", config=cfg)
    assert err["code"] == "invalid:loops.6.always_open" and "always open" in err["message"].lower()
    cfg["loops"]["6"]["always_open"] = True
    saved = await ask(client, 3, "settings/save", config=cfg)
    assert saved["loops"]["6"]["always_open"] is True


async def test_always_margin_is_0_1_to_3(hass, ufh, hass_ws_client):
    client = await hass_ws_client(hass)
    cfg = await ask(client, 1, "settings/get")
    for i, bad in enumerate((0, 3.5, True)):
        err = await fails(client, 2 + i, "settings/save", config={**cfg, "settings": {**cfg["settings"], "always_margin": bad}})
        assert err["code"] == "invalid:settings.always_margin"
        assert bad is True or "over its target" in err["message"]  # a yes/no is refused as not a number
    saved = await ask(client, 9, "settings/save", config={**cfg, "settings": {**cfg["settings"], "always_margin": 1}})
    assert saved["settings"]["always_margin"] == 1
