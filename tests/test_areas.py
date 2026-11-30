"""Rooms from Home Assistant areas: deciders, migration, validation, suggestions."""

from dataclasses import replace

import pytest

from custom_components.underfloor_heating.areas import (
    AreaInvalid,
    RtRoom,
    build,
    check,
    decider,
    settle,
    suggest,
)
from custom_components.underfloor_heating.decide import Demand
from custom_components.underfloor_heating.model import Config, Room, area_mode, default_config
from custom_components.underfloor_heating.rooms import room_wants

T = 1_000_000.0
NAMES = {"living_room": "Living Room", "kitchen": "Kitchen", "bathroom": "Bathroom", "toilet": "Toilet",
         "entryway": "Entryway", "utility_room": "Utility Room", "bedroom": "Bedroom"}
LIVING = RtRoom("rt_living", "Living room / kitchen", ("living_room", "kitchen"))
BED = RtRoom("rt_bed", "Bedroom", ("bedroom",))


def with_areas(areas: dict[int, list[str]], rules=None, base: Config | None = None) -> Config:
    c = base or default_config()
    loops = {n: replace(loop, areas=areas.get(n, [])) for n, loop in c.loops.items()}
    return replace(c, loops=loops, area_rules=rules or {})


def demand(room, temp, target, on=True):
    return Demand(room, on, temp, target, False, False, T)


# ---- who decides an area ----------------------------------------------------------


def test_area_in_a_room_thermostat_room_is_decided_by_that_room():
    d = decider("kitchen", {}, [LIVING], NAMES)
    assert (d.kind, d.id, d.room_id, d.name) == ("rt", "rt_living", "rt_living", "Living room / kitchen")


def test_room_thermostat_room_wins_over_a_rule():
    d = decider("kitchen", {"kitchen": {"mode": "keep_warm"}}, [LIVING], NAMES)
    assert d.kind == "rt"


def test_own_sensor():
    d = decider("toilet", {"toilet": {"mode": "sensor", "sensor": "sensor.toilet_temp"}}, [], NAMES)
    assert (d.kind, d.id, d.sensor, d.name) == ("sensor", "area:toilet", "sensor.toilet_temp", "Toilet")


def test_follow_takes_the_followed_areas_decider():
    rules = {"utility_room": {"mode": "follow", "follow_area": "toilet"},
             "toilet": {"mode": "sensor", "sensor": "sensor.toilet_temp"}}
    d = decider("utility_room", rules, [], NAMES)
    assert (d.kind, d.id, d.follow_area, d.base) == ("follow", "area:toilet", "toilet", "sensor")
    d = decider("utility_room", {"utility_room": {"mode": "follow", "follow_area": "kitchen"}}, [LIVING], NAMES)
    assert (d.kind, d.id, d.room_id, d.base) == ("follow", "rt_living", "rt_living", "rt")


def test_follow_of_an_undecided_area_or_a_circle_decides_nothing():
    d = decider("utility_room", {"utility_room": {"mode": "follow", "follow_area": "toilet"}}, [], NAMES)
    assert (d.kind, d.id, d.base) == ("follow", None, "none")
    circle = {"toilet": {"mode": "follow", "follow_area": "entryway"}, "entryway": {"mode": "follow", "follow_area": "toilet"}}
    assert decider("toilet", circle, [], NAMES).id is None


def test_keep_warm_and_none():
    assert decider("bathroom", {"bathroom": {"mode": "keep_warm"}}, [], NAMES).kind == "keep_warm"
    d = decider("bathroom", {}, [], NAMES)
    assert (d.kind, d.id) == ("none", None)
    assert decider("bathroom", {"bathroom": {"mode": "sensor"}}, [], NAMES).kind == "none"  # no sensor chosen


# ---- the configuration the room logic runs on ------------------------------------------------


def test_unsaved_areas_leave_the_old_rooms_exactly_as_they_are():
    c = default_config()
    loops = {**c.loops, 2: replace(c.loops[2], rooms=["rt_living"])}
    c = replace(c, loops=loops, rooms={"rt_living": Room("rt_living", "Living", "rt", order=[2])})
    assert not area_mode(c)
    built = build(c, [LIVING], NAMES)
    assert built.config is c and not built.keep_warm


def test_build_from_areas():
    rules = {"toilet": {"mode": "sensor", "sensor": "sensor.toilet_temp"},
             "utility_room": {"mode": "follow", "follow_area": "toilet"},
             "bathroom": {"mode": "keep_warm"}}
    c = with_areas({1: ["bathroom"], 2: ["living_room", "kitchen"], 3: ["kitchen"], 4: ["utility_room", "toilet", "entryway"]}, rules)
    built = build(c, [LIVING], NAMES)
    eff = built.config
    assert eff.loops[1].rooms == ["area:bathroom"]
    assert eff.loops[2].rooms == ["rt_living"] and eff.loops[3].rooms == ["rt_living"]
    assert eff.loops[4].rooms == ["area:toilet"]  # utility follows toilet; entryway has no decider
    assert eff.loops[5].rooms == [] and eff.loops[6].rooms == []
    living = eff.rooms["rt_living"]
    assert (living.source, living.name, living.order) == ("rt", "Living room / kitchen", [2, 3])
    toilet = eff.rooms["area:toilet"]
    assert (toilet.source, toilet.sensor, toilet.name, toilet.order) == ("local", "sensor.toilet_temp", "Toilet", [4])
    assert built.keep_warm == {"area:bathroom"}
    kinds = [(a, d.kind) for a, d in built.areas[4]]
    assert kinds == [("utility_room", "follow"), ("toilet", "sensor"), ("entryway", "none")]


def test_a_room_with_several_loops_keeps_its_stored_order_and_most_open():
    c = with_areas({2: ["living_room"], 3: ["kitchen"], 5: ["living_room"]})
    c = replace(c, area_rooms={"rt_living": Room("rt_living", "x", "rt", floor_sensor="sensor.floor", order=[5, 2], most_open=2)})
    room = build(c, [LIVING], NAMES).config.rooms["rt_living"]
    assert room.order == [5, 2, 3] and room.most_open == 2 and room.floor_sensor == "sensor.floor"


def test_room_logic_on_deciders_rt_room():
    c = with_areas({2: ["living_room"]})
    eff = build(c, [LIVING], NAMES).config
    w, _, why = room_wants(eff, {"rt_living": demand("rt_living", 20, 21.5)}, {}, T, "2026-11-30")
    assert w[2] is True and "Living room / kitchen" in why[2]
    assert w[1] is None  # no areas: no room logic, as before


def test_room_logic_keep_warm_opens_every_loop_of_the_area():
    c = with_areas({1: ["bathroom"], 6: ["bathroom"]}, {"bathroom": {"mode": "keep_warm"}})
    built = build(c, [], NAMES)
    assert built.config.rooms["area:bathroom"].most_open == 2
    kept = {rid: Demand(rid, True, None, None, False, False, T) for rid in built.keep_warm}
    w, _, _ = room_wants(built.config, kept, {}, T, "2026-11-30")
    assert w[1] is True and w[6] is True


def test_shared_loop_across_a_room_thermostat_room_and_a_local_area():
    rules = {"toilet": {"mode": "sensor", "sensor": "sensor.toilet_temp"}}
    c = with_areas({4: ["kitchen", "toilet"]}, rules)
    eff = build(c, [LIVING], NAMES).config
    assert eff.loops[4].rooms == ["rt_living", "area:toilet"] and 4 in eff.shared
    w, _, why = room_wants(eff, {"rt_living": demand("rt_living", 20, 21.5)}, {}, T, "2026-11-30")
    assert w[4] is True and "Living room / kitchen" in why[4]
    w, _, _ = room_wants(eff, {"rt_living": demand("rt_living", 22, 21.5, on=False)}, {}, T, "2026-11-30")
    assert w[4] is False


def test_own_sensor_without_a_reading_does_not_move_the_loop():
    c = with_areas({4: ["toilet"]}, {"toilet": {"mode": "sensor", "sensor": "sensor.toilet_temp"}})
    w, _, _ = room_wants(build(c, [], NAMES).config, {}, {}, T, "2026-11-30")
    assert w[4] is False  # no demand; the loop is not controllable either (decide: manual)


def test_unlinked_room_thermostat_areas_fall_back_to_rules():
    c = with_areas({2: ["kitchen"]}, {"kitchen": {"mode": "keep_warm"}})
    assert build(c, [], NAMES).config.loops[2].rooms == ["area:kitchen"]
    assert build(c, [LIVING], NAMES).config.loops[2].rooms == ["rt_living"]


# ---- saving ----------------------------------------------------------------------------


def test_check_refuses_an_unknown_area():
    with pytest.raises(AreaInvalid) as err:
        check(with_areas({3: ["garage"]}), NAMES, [])
    assert err.value.path == ["loops", "3", "areas"]


def test_check_refuses_a_sensor_rule_without_its_sensor():
    with pytest.raises(AreaInvalid) as err:
        check(with_areas({4: ["toilet"]}, {"toilet": {"mode": "sensor"}}), NAMES, [])
    assert err.value.path == ["area_rules", "toilet", "sensor"]


def test_check_refuses_a_bad_mode_and_follow_without_area():
    with pytest.raises(AreaInvalid) as err:
        check(with_areas({4: ["toilet"]}, {"toilet": {"mode": "guess"}}), NAMES, [])
    assert err.value.path == ["area_rules", "toilet", "mode"]
    for target in (None, "garage", "toilet"):
        with pytest.raises(AreaInvalid) as err:
            check(with_areas({4: ["toilet"]}, {"toilet": {"mode": "follow", "follow_area": target}}), NAMES, [])
        assert err.value.path == ["area_rules", "toilet", "follow_area"]


def test_check_refuses_follow_circles():
    rules = {"toilet": {"mode": "follow", "follow_area": "entryway"},
             "entryway": {"mode": "follow", "follow_area": "utility_room"},
             "utility_room": {"mode": "follow", "follow_area": "toilet"}}
    with pytest.raises(AreaInvalid) as err:
        check(with_areas({4: ["toilet"]}, rules), NAMES, [])
    assert err.value.path[:2] == ["area_rules", "toilet"] and "circle" in err.value.message


def test_check_keeps_only_rules_that_matter_and_ignores_rules_under_a_room():
    rules = {"toilet": {"mode": "follow", "follow_area": "entryway", "junk": 1},
             "entryway": {"mode": "keep_warm"},
             "bedroom": {"mode": "sensor"},  # broken, but no loop heats it
             "kitchen": {"mode": "sensor"}}  # broken, but Room Thermostat decides it
    c = check(with_areas({4: ["toilet", "toilet"], 2: ["kitchen"]}, rules), NAMES, [LIVING])
    assert c.area_rules == {"toilet": {"mode": "follow", "follow_area": "entryway"}, "entryway": {"mode": "keep_warm"}}
    assert c.loops[4].areas == ["toilet"]


def test_settle_carries_the_old_rooms_floor_settings_over():
    c = default_config()
    loops = {**c.loops, 2: replace(c.loops[2], rooms=["rt_living"]), 3: replace(c.loops[3], rooms=["rt_living"]),
             4: replace(c.loops[4], rooms=["toilet"])}
    legacy = replace(c, loops=loops, rooms={
        "rt_living": Room("rt_living", "Living", "rt", floor_sensor="sensor.lf", order=[3, 2], most_open=2),
        "toilet": Room("toilet", "Toilet", "local", sensor="sensor.toilet_temp", window_sensor="binary_sensor.tw", order=[4])})
    new = with_areas({2: ["living_room"], 3: ["kitchen"], 4: ["toilet"]},
                     {"toilet": {"mode": "sensor", "sensor": "sensor.toilet_temp"}}, base=legacy)
    out = settle(new, legacy, [LIVING], NAMES, {})
    assert out.area_rooms["rt_living"].order == [3, 2] and out.area_rooms["rt_living"].most_open == 2
    assert out.area_rooms["rt_living"].floor_sensor == "sensor.lf"
    assert out.area_rooms["area:toilet"].window_sensor == "binary_sensor.tw"
    assert out.rooms == legacy.rooms and out.loops[2].rooms == ["rt_living"]  # the old list stays, for a rollback


def test_saved_config_round_trips():
    c = with_areas({4: ["toilet"]}, {"toilet": {"mode": "keep_warm"}})
    c = replace(c, area_rooms={"area:toilet": Room("area:toilet", "Toilet", "local", order=[4])})
    back = Config.from_dict(c.to_dict())
    assert back.loops[4].areas == ["toilet"] and back.area_rules == c.area_rules
    assert back.area_rooms["area:toilet"].order == [4]
    old = Config.from_dict({"loops": {"1": {"rooms": ["x"]}}})  # an older store
    assert old.loops[1].areas == [] and old.area_rules == {} and not area_mode(old)


# ---- suggestions ----------------------------------------------------------------------------


def test_suggestions_from_old_rooms():
    c = default_config()
    loops = {**c.loops,
             1: replace(c.loops[1], rooms=["bathroom"]),
             2: replace(c.loops[2], rooms=["rt_living"]),
             4: replace(c.loops[4], rooms=["rt_hall"]),
             5: replace(c.loops[5], rooms=["rt_bed_old"]),
             6: replace(c.loops[6], rooms=["den"])}
    rooms = {"bathroom": Room("bathroom", "Bathroom", "local", sensor="sensor.bath"),
             "den": Room("den", "Den", "local", sensor="sensor.den_temp"),
             "super": Room("super", "super room", "local")}
    c = replace(c, loops=loops, rooms=rooms)
    rt = [LIVING, RtRoom("rt_hall", "Utility / Toilet / Entryway Thermostat"), RtRoom("rt_bed_old", "Bedroom Thermostat")]
    s = suggest(c, rt, NAMES, {"sensor.den_temp": "kitchen"})
    assert s["loops"]["1"] == ["bathroom"]
    assert s["loops"]["2"] == ["living_room", "kitchen"]  # the Room Thermostat room's areas
    assert s["loops"]["4"] == ["utility_room", "toilet", "entryway"]  # by name, split
    assert s["loops"]["5"] == ["bedroom"]  # "Thermostat" ignored
    assert s["loops"]["6"] == ["kitchen"]  # the room's sensor is in Kitchen
    assert s["loops"]["3"] == []
    assert s["rules"]["bathroom"] == {"mode": "sensor", "sensor": "sensor.bath", "target": 21.0}
    assert "kitchen" not in s["rules"]  # decided by Living room / kitchen
    assert s["unmatched"] == [{"id": "super", "name": "super room", "loops": []}]
    assert s["was"]["2"] == ["Living room / kitchen"]


# ---- an area on its own sensor decides like a room: below its target opens ------------------------

from custom_components.underfloor_heating.areas import sensor_demand  # noqa: E402


def test_sensor_area_below_target_wants_heat_with_hysteresis():
    assert sensor_demand(False, False, 20.6, 21.0) == (True, False)  # below target − 0.3
    assert sensor_demand(False, False, 20.8, 21.0) == (False, False)  # inside the band: stays off
    assert sensor_demand(True, False, 21.2, 21.0) == (True, False)  # inside the band: stays on
    assert sensor_demand(True, False, 21.3, 21.0) == (False, False)  # released at target + 0.3


def test_sensor_area_without_a_reading_asks_nothing():
    assert sensor_demand(True, False, None, 21.0) is None


def test_sensor_area_frost():
    assert sensor_demand(False, False, 4.9, 21.0) == (True, True)
    assert sensor_demand(True, True, 5.5, 21.0)[1] is True  # recovers 1 °C above
    assert sensor_demand(True, True, 6.0, 21.0)[1] is False


def test_sensor_rule_target_in_build_and_check():
    c = with_areas({4: ["toilet"]}, {"toilet": {"mode": "sensor", "sensor": "sensor.t"}})
    built = build(c, [], NAMES)
    assert built.targets == {"area:toilet": 21.0}  # default
    assert check(c, NAMES, []).area_rules["toilet"] == {"mode": "sensor", "sensor": "sensor.t", "target": 21.0}
    c = with_areas({4: ["toilet"]}, {"toilet": {"mode": "sensor", "sensor": "sensor.t", "target": 19.5}})
    assert build(c, [], NAMES).targets == {"area:toilet": 19.5}
    for bad in (9.5, 30.5, "x", True):
        with pytest.raises(AreaInvalid) as err:
            check(with_areas({4: ["toilet"]}, {"toilet": {"mode": "sensor", "sensor": "sensor.t", "target": bad}}), NAMES, [])
        assert err.value.path == ["area_rules", "toilet", "target"]


def test_sensor_area_opens_its_loop_below_target():
    c = with_areas({4: ["toilet"]}, {"toilet": {"mode": "sensor", "sensor": "sensor.t", "target": 21.0}})
    eff = build(c, [], NAMES).config
    w, _, why = room_wants(eff, {"area:toilet": demand("area:toilet", 20.5, 21.0)}, {}, T, "2026-11-30")
    assert w[4] is True and "Toilet" in why[4]
    w, _, _ = room_wants(eff, {"area:toilet": demand("area:toilet", 21.4, 21.0, on=False)}, {}, T, "2026-11-30")
    assert w[4] is False


def test_sensor_area_shares_a_loop_with_a_room_thermostat_room():
    c = with_areas({4: ["kitchen", "toilet"]}, {"toilet": {"mode": "sensor", "sensor": "sensor.t", "target": 21.0}})
    eff = build(c, [LIVING], NAMES).config
    demands = {"rt_living": demand("rt_living", 21.2, 21.5, on=False), "area:toilet": demand("area:toilet", 20.0, 21.0)}
    w, _, why = room_wants(eff, demands, {}, T, "2026-11-30")
    assert w[4] is True and "Toilet" in why[4]  # the colder member opens it
    demands["rt_living"] = demand("rt_living", 23.5, 21.5, on=False)  # 2 °C over, past the 1.5 margin
    w, _, why = room_wants(eff, demands, {}, T, "2026-11-30")
    assert w[4] is False and "over target" in why[4]
