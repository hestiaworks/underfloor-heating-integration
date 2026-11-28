"""The manifold's description: loops, rooms, shared loops and settings."""

from dataclasses import replace

from custom_components.underfloor_heating.const import DEFAULT_RELAYS
from custom_components.underfloor_heating.model import (
    Config, Room, Shared, default_config, default_surface, floor_minimum, guard_defaults, shared_loops,
)


def mapped() -> Config:
    cfg = default_config()
    loops = dict(cfg.loops)
    for n in (1, 2, 3, 4):
        loops[n] = replace(loops[n], rooms=["living_room"])
    loops[5] = replace(loops[5], name="Hall/Study/Store", rooms=["entryway", "toilet", "utility"])
    loops[6] = replace(loops[6], rooms=["bathroom"])
    rooms = {
        "living_room": Room("living_room", "Living room", "rt", None, None, 27, [2, 1, 3, 4], 2),
        "entryway": Room("entryway", "Entryway", "local", None, None, 27, [5], 1),
        "toilet": Room("toilet", "Toilet", "local", "sensor.hall_temperature", None, 27, [5], 1),
        "utility": Room("utility", "Utility room", "local", None, None, 27, [5], 1),
        "bathroom": Room("bathroom", "Bathroom", "local", None, "sensor.bath_floor", 29, [6], 1),
    }
    settings = replace(cfg.settings, flow_one={"2": 1.9, "0": 0.3}, flow_all={"2": 1.3})
    return replace(cfg, loops=loops, rooms=rooms, settings=settings, shared={5: Shared(5, "chosen", "entryway", "toilet", 1.5)})


def test_defaults():
    cfg = default_config()
    assert sorted(cfg.loops) == [1, 2, 3, 4, 5, 6]
    assert all(loop.valve_type == "no" for loop in cfg.loops.values())
    assert {n: loop.relay for n, loop in cfg.loops.items()} == DEFAULT_RELAYS
    assert cfg.loops[3].name == "Loop 3"
    assert (cfg.settings.guard_warn, cfg.settings.guard_cut) == (43, 48)
    assert floor_minimum(cfg.settings) == 42
    assert cfg.settings.min_open_s == 3600 and cfg.settings.min_closed_s == 1800
    assert cfg.settings.season is True and cfg.settings.pump_plug is None


def test_round_trip():
    cfg = mapped()
    assert Config.from_dict(cfg.to_dict()) == cfg


def test_shared_loops():
    assert shared_loops(mapped()) == {5}
    assert shared_loops(default_config()) == set()


def test_guard_follows_mixing():
    assert guard_defaults(40) == (45, 50)


def test_bathroom_surface_default():
    assert default_surface("Bathroom") == 29
    assert default_surface("Toilet") == 27


def test_unknown_keys_ignored():
    d = mapped().to_dict()
    d["something_new"] = 1
    d["settings"]["future_field"] = True
    del d["settings"]["rotate"]
    d["loops"]["2"]["flow_all"] = 1.0  # per-loop readings from 0.2.x are dropped
    del d["settings"]["flow_all"]
    cfg = Config.from_dict(d)
    assert cfg.settings.rotate is False
    assert cfg.settings.flow_all == {} and cfg.settings.flow_one == {"2": 1.9, "0": 0.3}
    assert cfg.rooms["toilet"].sensor == "sensor.hall_temperature"


def test_floor_margin_is_a_setting():
    cfg = default_config()
    assert cfg.settings.floor_margin == 4
    s = replace(cfg.settings, mixing=30, floor_margin=2.5)
    assert floor_minimum(s) == 32.5
