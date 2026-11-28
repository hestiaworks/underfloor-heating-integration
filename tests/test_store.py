"""What the module remembers across restarts, and its decision log."""

from dataclasses import replace

from custom_components.underfloor_heating.decide import Guard, LoopState
from custom_components.underfloor_heating.decisions import log_decision
from custom_components.underfloor_heating.model import Room, default_config
from custom_components.underfloor_heating.rooms import RoomState
from custom_components.underfloor_heating.stats import DayStats
from custom_components.underfloor_heating.store import Entry, Link, UfhStore

T = 1_000_000.0


async def test_round_trip(hass):
    store = UfhStore(hass)
    cfg = default_config()
    store.config = replace(cfg, rooms={"bathroom": Room("bathroom", "Bathroom", "local", order=[6])})
    store.loops = {n: LoopState(n % 2 == 0, T + n, "manual", n % 2 == 0) for n in range(1, 7)}
    store.loops[3] = LoopState(True, T, "auto", None, True)
    store.rooms = {"living_room": RoomState(1, T - 60, 2, "2026-11-28")}
    store.heard = {"living_room"}
    store.guard = Guard("cut", T - 5)
    store.links = {"ebus_boiler": Link("abc", "0.1.6")}
    store.days = {"2026-11-28": DayStats("2026-11-28", {1: 30.0, 5: 12.5}, 40.0, 3.2)}
    store.log = [Entry(T, "Loop 1 · North opened", "By hand", "Underfloor", 1, True)]
    store.setup = {"step": 3, "actuator_s": 190}
    store.last_opened = {1: T - 100}
    store.exercise_last = T - 86400
    await store.async_save_now()

    again = UfhStore(hass)
    await again.async_load()
    for attr in ("config", "loops", "rooms", "heard", "guard", "links", "days", "log", "setup", "last_opened", "exercise_last"):
        assert getattr(again, attr) == getattr(store, attr), attr


async def test_old_store_loads(hass):
    store = UfhStore(hass)
    await store._store.async_save({"loops": {"1": {"open": True, "changed_at": T, "mode": "manual", "hold": True}},
                                   "unknown": 1})
    await store.async_load()
    assert store.loops[1].surface_closed is False
    assert store.guard.state == "ok" and store.heard == set() and store.config.loops[6].name == "Loop 6"


async def test_log_trims_to_30_days(hass):
    store = UfhStore(hass)
    store.add_log(Entry(T - 31 * 86400, "old", "", "Underfloor"), now=T)
    store.add_log(Entry(T - 29 * 86400, "kept", "", "Underfloor"), now=T)
    assert [e.what for e in store.log] == ["kept"]


async def test_logbook_entry_written(hass):
    hass.config.components.add("logbook")
    seen = []
    hass.bus.async_listen("logbook_entry", lambda e: seen.append(e.data))
    store = UfhStore(hass)
    log_decision(hass, store, "Loop 2 · Centre closed", "By hand, on this page", loop=2, open_=False, now=T)
    await hass.async_block_till_done()
    assert store.log[-1] == Entry(T, "Loop 2 · Centre closed", "By hand, on this page", "Underfloor", 2, False)
    assert seen and seen[0]["name"] == "Underfloor heating" and "Centre closed" in seen[0]["message"]
