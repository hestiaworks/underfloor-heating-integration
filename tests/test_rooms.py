"""Room logic: one loop, several loops in order, a loop shared by several rooms."""

from dataclasses import replace

from custom_components.underfloor_heating.decide import Demand
from custom_components.underfloor_heating.model import Room, Shared, default_config
from custom_components.underfloor_heating.rooms import RoomState, fresh, room_wants, shared_wants

T = 1_000_000.0
H = 3600


def cfg(rotate=False, roles="automatic", opener=None, closer=None):
    c = default_config()
    loops = dict(c.loops)
    for n in (1, 2, 3, 4):
        loops[n] = replace(loops[n], rooms=["living_room"])
    loops[5] = replace(loops[5], rooms=["entryway", "toilet", "utility"])
    loops[6] = replace(loops[6], rooms=["bathroom"])
    rooms = {
        "living_room": Room("living_room", "Living room", "rt", order=[2, 1, 3, 4], most_open=2),
        "entryway": Room("entryway", "Entryway", "rt", order=[5]),
        "toilet": Room("toilet", "Toilet", "rt", order=[5]),
        "utility": Room("utility", "Utility room", "rt", order=[5]),
        "bathroom": Room("bathroom", "Bathroom", "rt", order=[6]),
    }
    return replace(c, loops=loops, rooms=rooms, shared={5: Shared(5, roles, opener, closer, 1.5)},
                   settings=replace(c.settings, rotate=rotate))


def d(room, temp, target, on=True, at=T):
    return Demand(room, on, temp, target, False, False, at)


def test_single_loop_room():
    w, _, why = room_wants(cfg(), {"bathroom": d("bathroom", 21, 22)}, {}, T, "2026-11-28")
    assert w[6] is True and "Bathroom" in why[6]
    w, _, _ = room_wants(cfg(), {"bathroom": d("bathroom", 23, 22, on=False)}, {}, T, "2026-11-28")
    assert w[6] is False


def test_multi_room_opens_leaders_in_order():
    w, _, why = room_wants(cfg(), {"living_room": d("living_room", 20.9, 21.5)}, {}, T, "2026-11-28")
    assert (w[2], w[1], w[3], w[4]) == (True, True, False, False)
    assert "2 → 1 → 3 → 4" in why[2]


def test_adds_next_after_two_hours_behind():
    c = cfg()
    behind = lambda at: {"living_room": d("living_room", 20.4, 21.5, at=at)}  # 1.1 below, renewed
    _, st, _ = room_wants(c, behind(T), {}, T, "2026-11-28")
    w, st2, _ = room_wants(c, behind(T + 1.9 * H), st, T + 1.9 * H, "2026-11-28")
    assert w[3] is False
    w, st3, _ = room_wants(c, behind(T + 2 * H), st, T + 2 * H, "2026-11-28")
    assert w[3] is True and st3["living_room"].added == 1
    close = {"living_room": d("living_room", 20.6, 21.5, at=T + 1.95 * H)}  # 0.9 below: the timer resets
    _, st4, _ = room_wants(c, close, st2, T + 1.95 * H, "2026-11-28")
    assert st4["living_room"].behind_since is None


def test_extras_close_first():
    c = cfg()
    st = {"living_room": RoomState(added=1, behind_since=None, lead_shift=0, shift_day="2026-11-28")}
    w, st2, _ = room_wants(c, {"living_room": d("living_room", 20.7, 21.5)}, st, T, "2026-11-28")
    assert (w[2], w[1], w[3]) == (True, True, False)
    assert st2["living_room"].added == 0


def test_rotation_shifts_daily():
    c = cfg(rotate=True)
    _, st, _ = room_wants(c, {"living_room": d("living_room", 20.9, 21.5)}, {}, T, "2026-11-28")
    tomorrow = {"living_room": d("living_room", 20.9, 21.5, at=T + 24 * H)}
    w, _, _ = room_wants(c, tomorrow, st, T + 24 * H, "2026-11-29")
    assert [n for n in (1, 2, 3, 4) if w[n]] == [1, 3]
    w, _, _ = room_wants(cfg(), tomorrow, st, T + 24 * H, "2026-11-29")
    assert [n for n in (1, 2, 3, 4) if w[n]] == [1, 2]


def five():
    c = cfg()
    return c, c.shared[5], [c.rooms["entryway"], c.rooms["toilet"], c.rooms["utility"]]


def test_shared_automatic_roles():
    c, sh, rooms = five()
    dem = {"entryway": d("entryway", 19.2, 21), "toilet": d("toilet", 20.1, 21)}
    want, why, opener, closer = shared_wants(sh, rooms, dem, T)
    assert (want, opener, closer) == (True, "entryway", "toilet")
    dem["toilet"] = d("toilet", 21.0, 21)
    assert shared_wants(sh, rooms, dem, T)[0] is False


def test_shared_closes_early_over_margin():
    c, sh, rooms = five()
    dem = {"entryway": d("entryway", 19.2, 21), "toilet": d("toilet", 22.6, 21)}
    want, why, _, _ = shared_wants(sh, rooms, dem, T)
    assert want is False and "Toilet" in why and "1.6" in why


def test_shared_chosen_roles():
    c = cfg(roles="chosen", opener="toilet", closer="entryway")
    rooms = [c.rooms["entryway"], c.rooms["toilet"], c.rooms["utility"]]
    dem = {"entryway": d("entryway", 19.2, 21), "toilet": d("toilet", 20.1, 21)}
    _, _, opener, closer = shared_wants(c.shared[5], rooms, dem, T)
    assert (opener, closer) == ("toilet", "entryway")


def test_stale_demand_closes_after_minimum():
    old = {"bathroom": d("bathroom", 20, 22, at=T - 601)}
    assert fresh(old["bathroom"], T) is None
    w, _, why = room_wants(cfg(), old, {}, T, "2026-11-28")
    assert w[6] is False and "not heard from room thermostat" in why[6].lower()


# 0.7.0: a loop that is always open in the heating season (the Living Room's window side).

def always(n=2, rotate=False, margin=0.5):
    c = cfg(rotate=rotate)
    loops = dict(c.loops)
    loops[n] = replace(loops[n], always_open=True)
    return replace(c, loops=loops, settings=replace(c.settings, always_margin=margin))


def test_an_always_open_loop_opens_with_the_room_at_target():
    w, _, why = room_wants(always(), {"living_room": d("living_room", 21.5, 21.5, on=False)}, {}, T, "2026-11-28")
    assert w[2] is True and why[2] == "Always open in the heating season"
    assert (w[1], w[3], w[4]) == (False, False, False)


def test_an_always_open_loop_with_no_word_from_the_room_stays_open():
    w, _, _ = room_wants(always(), {}, {}, T, "2026-11-28")
    assert w[2] is True and w[1] is False


def test_an_always_open_loop_takes_no_place_in_the_order():
    w, _, why = room_wants(always(), {"living_room": d("living_room", 20.9, 21.5)}, {}, T, "2026-11-28")
    assert (w[2], w[1], w[3], w[4]) == (True, True, True, False)
    assert "1 → 3 → 4" in why[1]


def test_an_always_open_loop_closes_over_the_margin_and_reopens_at_target():
    c = always()
    w, _, why = room_wants(c, {"living_room": d("living_room", 22.1, 21.5, on=False)}, {}, T, "2026-11-28")
    assert w[2] is False and "0.6 °C over target" in why[2] and "0.5 °C margin" in why[2]
    w, _, why = room_wants(c, {"living_room": d("living_room", 21.7, 21.5, on=False)}, {}, T, "2026-11-28", prev={2: False})
    assert w[2] is False and "reopens at target" in why[2]
    w, _, _ = room_wants(c, {"living_room": d("living_room", 21.5, 21.5, on=False)}, {}, T, "2026-11-28", prev={2: False})
    assert w[2] is True
    w, _, _ = room_wants(c, {"living_room": d("living_room", 21.9, 21.5, on=False)}, {}, T, "2026-11-28", prev={2: True})
    assert w[2] is True  # still within the margin


def test_the_margin_is_the_setting():
    w, _, _ = room_wants(always(margin=1.0), {"living_room": d("living_room", 22.1, 21.5, on=False)}, {}, T, "2026-11-28")
    assert w[2] is True


def test_rotation_skips_an_always_open_loop():
    c = always(rotate=True)
    _, st, _ = room_wants(c, {"living_room": d("living_room", 20.9, 21.5)}, {}, T, "2026-11-28")
    tomorrow = {"living_room": d("living_room", 20.9, 21.5, at=T + 24 * H)}
    w, _, _ = room_wants(c, tomorrow, st, T + 24 * H, "2026-11-29")
    assert [n for n in (1, 2, 3, 4) if w[n]] == [2, 3, 4]  # 1 → 3 → 4 shifted to 3 → 4 → 1, plus 2


def test_an_always_open_shared_loop_closes_when_its_warmest_room_is_over_the_margin():
    c = always(n=5)
    cool = {r: d(r, 21.0, 21.0, on=False) for r in ("entryway", "toilet", "utility")}
    w, _, _ = room_wants(c, cool, {}, T, "2026-11-28")
    assert w[5] is True
    w, _, _ = room_wants(c, {**cool, "toilet": d("toilet", 21.6, 21.0, on=False)}, {}, T, "2026-11-28")
    assert w[5] is False
