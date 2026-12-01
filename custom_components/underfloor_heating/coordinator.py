"""Runs the manifold: reads the house, decides every loop, writes the relays.

It reacts at once to the relays, the manifold sensors, the pump plug and room
demands, and runs a 60 s tick for timers, renewals and the daily numbers.
Every write goes through `switch.turn_on/turn_off` on the configured relay.

The first start moves nothing: each loop starts manual, in the state its relay
reports. A relay changed from outside the module makes that loop manual, in
the new state; nothing writes it back.
"""

from __future__ import annotations

import asyncio
import logging
import math
from dataclasses import asdict, replace
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from . import diagnostics, rooms as room_logic
from .areas import PREFIX, Built, RtRoom, build, lost_floor_sensors, sensor_demand
from .asking import CHECK_STEP_S, SETTLE_S, any_open, check_plan, decide as work_out, flags, levels_from, numbers
from .const import (
    DOMAIN,
    FLOOR_LABEL,
    FLOOR_SOURCE,
    GUARD_RECOVER_S,
    MISMATCH_S,
    RENEW_S,
    REQUEST_TTL,
    SIGNAL_UPDATE,
)
from .decide import Demand, Guard, Inputs, LoopState, Verdict, controllable, decide, next_guard
from .decisions import log_decision
from .heat import heat_kw, loop_flow, shares
from .history import raw_series
from .model import fixed_ask, floor_minimum
from .pump import pump_wanted
from .stats import DayStats, accumulate
from .store import UfhStore
from .valves import ValveTrack, needs_resend, relay_means_open, relay_on, reported

_LOGGER = logging.getLogger(__name__)
TICK = timedelta(seconds=60)
RT_GONE_S = 60  # a Room Thermostat room missing this long, over two passes, while Room Thermostat runs: deleted
SENSOR_STALE_S = 90 * 60  # an area's own sensor: a reading older than this is no reading
OWN_REPORT_S = 15  # a relay report this soon after our own write of that state is ours
OVERRIDE_S = 1800  # Setup gives the loops back 30 min after its last step
UNAVAILABLE = ("unavailable", "unknown", "")


def _float(state) -> float | None:
    if state is None or state.state in UNAVAILABLE:
        return None
    try:
        value = float(state.state)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


class UfhCoordinator:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, store: UfhStore) -> None:
        self.hass = hass
        self.entry = entry
        self.store = store
        self.tracks: dict[int, ValveTrack] = {}
        self.last_resend: dict[int, float] = {}
        self.unknown_since: dict[int, float | None] = {}
        self.demands: dict[str, Demand] = store.demands  # kept across restarts
        self.verdicts: dict[int, Verdict] = {}
        self.pass_demands: dict[str, Demand] = {}  # every decider's demand in the last pass (areas included)
        self.last_built: Built | None = None
        # Room Thermostat room → (passes its entity has had no state, since when)
        self._rt_gone: dict[str, tuple[int, float]] = {}
        self.valves: dict[int, str] = {}
        self.controllable: dict[int, bool] = {}
        self.problems: list[diagnostics.Problem] = []
        self.exercise: dict[str, Any] | None = None
        self.override: dict[int, bool] | None = None  # Setup: one loop open alone
        self.override_since: float | None = None
        self.override_until: float | None = None
        self.pump_hold: bool | None = None  # Setup: the pump plug held on or off for calibration
        self.recent: dict[int, list[tuple[bool, float]]] = {}  # what we wrote lately, per loop
        self.opened_at: float | None = None
        self.all_closed_at: float | None = None
        self.pump_on: bool | None = None
        self.request_at: float | None = None
        self.request_flow: float | None = None
        self.boiler_ok_at: float | None = None  # when the boiler last took a request: Linked modules shows it
        self.ask_check: dict[str, Any] | None = None  # Check now: plan, step, time held at this step
        self.last_acc: float | None = None
        self.supply: float | None = None
        self.ret: float | None = None
        self.heating_season = True
        self._lock = asyncio.Lock()
        self._stopped = False
        self._unsubs: list = []
        self._watch: list = []

    # ---- life cycle -----------------------------------------------------

    async def async_start(self) -> None:
        now = self._now()
        cfg = self.store.config
        for n, loop in cfg.loops.items():
            relay = self._relay(n)
            if n not in self.store.loops:
                # First start: adopt whatever the relay says, move nothing.
                is_open = relay_means_open(relay, loop.valve_type) if relay is not None else True
                self.store.loops[n] = LoopState(is_open, now, "manual", is_open if relay is not None else None)
            st = self.store.loops[n]
            self.tracks[n] = ValveTrack(st.open if relay is not None else None, None, None)
        self._watch_entities()
        self._unsubs.append(async_track_time_interval(self.hass, self._tick, TICK))
        self._unsubs.append(async_track_time_change(self.hass, self._ask_daily, hour=12, minute=0, second=0))
        self._unsubs.append(async_call_later(self.hass, 30, self._ask_soon))
        await self.evaluate("start")

    async def async_stop(self) -> None:
        self._stopped = True
        for unsub in self._unsubs + self._watch:
            unsub()
        self._unsubs, self._watch = [], []
        await self.store.async_save_now()

    def _watch_entities(self) -> None:
        for unsub in self._watch:
            unsub()
        cfg = self.store.config
        relays = [loop.relay for loop in cfg.loops.values()]
        self._watch = [async_track_state_change_event(self.hass, relays, self._relay_changed)]
        others = [cfg.supply, cfg.ret]
        rooms = list(cfg.rooms.values()) + list(cfg.area_settings.values())
        others += [r.floor_sensor for r in rooms if r.floor_sensor]
        others += [r.window_sensor for r in rooms if r.window_sensor]
        if cfg.settings.pump_plug:
            others.append(cfg.settings.pump_plug)
        others += [r["sensor"] for r in cfg.area_rules.values() if r.get("mode") == "sensor" and r.get("sensor")]
        self._watch.append(async_track_state_change_event(self.hass, others, self._other_changed))

    def config_changed(self) -> None:
        self._watch_entities()
        self.hass.async_create_task(self.evaluate("settings changed"))

    # ---- reading the house ----------------------------------------------

    def _now(self) -> float:
        return dt_util.utcnow().timestamp()

    def _relay(self, n: int) -> bool | None:
        state = self.hass.states.get(self.store.config.loops[n].relay)
        if state is None or state.state not in ("on", "off"):
            return None
        return state.state == "on"

    def _rt_climates(self) -> list:
        reg = er.async_get(self.hass)
        out = []
        for entry in reg.entities.values():
            if entry.platform == "room_thermostat" and entry.domain == "climate":
                state = self.hass.states.get(entry.entity_id)
                if state is not None:
                    out.append((entry, state))
        return out

    def rt_rooms(self, counting: bool = False) -> list[RtRoom]:
        """Room Thermostat's rooms and their areas, read from its climate entities while linked.

        What was last read is remembered: while an entity is missing, unavailable or says nothing about
        its areas (a restart, a reload), the room keeps the areas it had. A room counts as deleted, and is
        forgotten, once its registry entry is gone, or while Room Thermostat is loaded its entity has had
        no state for two passes in a row (`counting`: this is a pass)."""
        if "room_thermostat" not in self.store.links:
            return []
        loaded = any(e.state is ConfigEntryState.LOADED for e in self.hass.config_entries.async_entries("room_thermostat"))
        cache = self.store.rt_areas
        out: dict[str, RtRoom] = {}
        for entry in er.async_get(self.hass).entities.values():
            if entry.platform != "room_thermostat" or entry.domain != "climate":
                continue
            state = self.hass.states.get(entry.entity_id)
            a = state.attributes if state is not None else {}
            rid = a.get("room_id") or entry.unique_id
            if state is not None and state.state not in UNAVAILABLE and isinstance(a.get("areas"), (list, tuple)):
                record = {"name": a.get("friendly_name") or rid, "areas": [x for x in a["areas"] if isinstance(x, str)],
                          "floor": a.get("floor") is not False}  # older Room Thermostat: no attribute, floor as before
                if cache.get(rid) != record:
                    cache[rid] = record
                    self.store.schedule_save()
                self._rt_gone.pop(rid, None)
                live = True
            elif rid in cache:
                record, live = cache[rid], False
                if state is None and loaded and counting:
                    passes, since = self._rt_gone.get(rid, (0, self._now()))
                    self._rt_gone[rid] = (passes + 1, since)
                elif state is not None or not loaded:
                    self._rt_gone.pop(rid, None)
                passes, since = self._rt_gone.get(rid, (0, None))
                if passes >= 2 and since is not None and self._now() - since >= RT_GONE_S:
                    continue  # deleted: dropped from the cache below
            else:
                continue
            out[rid] = RtRoom(rid, record["name"], tuple(record["areas"]), record.get("floor") is not False, live)
        for rid in [r for r in cache if r not in out]:
            del cache[rid]
            self._rt_gone.pop(rid, None)
            self.store.schedule_save()
        return list(out.values())

    def area_names(self) -> dict[str, str]:
        return {a.id: a.name for a in ar.async_get(self.hass).async_list_areas()}

    def built(self, counting: bool = False) -> Built:
        """What the room logic runs on: the old rooms until areas are saved, then deciders from areas."""
        return build(self.store.config, self.rt_rooms(counting), self.area_names())

    def _season(self) -> bool:
        if "room_thermostat" in self.store.links:
            for _entry, state in self._rt_climates():
                value = state.attributes.get("heating_season")
                if isinstance(value, bool):
                    return value
        return self.store.config.settings.season

    # ---- events -----------------------------------------------------------

    @callback
    def _relay_changed(self, event: Event) -> None:
        entity_id = event.data["entity_id"]
        n = next((n for n, loop in self.store.config.loops.items() if loop.relay == entity_id), None)
        if n is None:
            return
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if new is None or new.state not in ("on", "off"):
            self.hass.async_create_task(self.evaluate("relay unavailable"))
            return
        loop = self.store.config.loops[n]
        is_open = relay_means_open(new.state == "on", loop.valve_type)
        st = self.store.loops[n]
        track = self.tracks.get(n, ValveTrack(None, None, None))
        came_back = old is None or old.state not in ("on", "off")
        if came_back:
            if st.mode == "manual" and st.hold is None:
                self.store.loops[n] = replace(st, open=is_open, hold=is_open, changed_at=self._now())
                self.tracks[n] = ValveTrack(is_open, None, None)
            else:
                # Back after a Zigbee drop: send the wanted state at once if it differs.
                self.tracks[n] = ValveTrack(None, None, None)
            self.hass.async_create_task(self.evaluate("relay back"))
            return
        now = self._now()
        ours = any(o == is_open and now - t <= OWN_REPORT_S for o, t in self.recent.get(n, []))
        if track.sent_open is not None and is_open != track.sent_open and not ours:
            # Someone else moved it: the loop becomes manual in the new state.
            self.store.loops[n] = replace(st, open=is_open, hold=is_open, changed_at=now,
                                          mode="auto" if self.controllable.get(n) else "manual")
            self.tracks[n] = ValveTrack(is_open, now, None)
            log_decision(self.hass, self.store, f"{loop.name} {'opened' if is_open else 'closed'}",
                         "The relay was changed outside the module; the loop is now set by hand", n, is_open)
        self.hass.async_create_task(self.evaluate("relay changed"))

    @callback
    def _other_changed(self, event: Event) -> None:
        self.hass.async_create_task(self.evaluate("sensor"))

    async def _tick(self, _now) -> None:
        await self.evaluate("tick")

    # ---- commands -----------------------------------------------------------

    async def set_loop(self, n: int, mode: str) -> None:
        st = self.store.loops[n]
        if mode == "auto":
            if not self.controllable.get(n):
                return
            self.store.loops[n] = replace(st, mode="auto", hold=None)
            why = "Given back to Room Thermostat"
        else:
            hold = mode == "open"
            self.store.loops[n] = replace(st, hold=hold)
            why = "Held by hand" if self.controllable.get(n) else "Set by hand on this page"
        log_decision(self.hass, self.store, f"{self.store.config.loops[n].name} set to {mode.capitalize()}", why)
        await self.evaluate("set loop")
        await self.store.async_save_now()

    async def isolate(self, n: int) -> None:
        """Setup: only loop n open, every other closed, until restore()."""
        self.override = {m: m == n for m in self.store.config.loops}
        self.override_since = self._now()
        self.override_until = self.override_since + OVERRIDE_S
        await self.evaluate("setup isolate")

    async def open_all(self) -> None:
        """Setup: every loop open, for the all-open rotameter readings."""
        self.override = {m: True for m in self.store.config.loops}
        self.override_since = self._now()
        self.override_until = self.override_since + OVERRIDE_S
        await self.evaluate("setup open all")

    async def hold_pump(self, on: bool | None) -> None:
        """Setup: hold the pump plug on or off while loops are held; None gives it back."""
        self.pump_hold = on if self.override is not None else None
        await self.evaluate("setup pump")

    async def restore(self) -> None:
        self.override = None
        self.override_since = self.override_until = None
        self.pump_hold = None
        await self.evaluate("setup restore")

    async def set_all_auto(self) -> None:
        for n, st in self.store.loops.items():
            if self.controllable.get(n) and st.hold is not None:
                self.store.loops[n] = replace(st, mode="auto", hold=None)
        await self.evaluate("all auto")

    async def set_demand(self, d: Demand) -> None:
        prev = self.demands.get(d.room)
        since = None
        if d.window_open:
            since = prev.window_since if prev is not None and prev.window_open and prev.window_since else d.at
        self.demands[d.room] = replace(d, window_since=since)
        self.store.heard.add(d.room)
        self.store.schedule_save()
        await self.evaluate("room demand")

    async def run_exercise(self) -> None:
        now = self._now()
        order = sorted(self.store.config.loops)
        self.exercise = {"order": order, "i": 0, "until": now + self.store.config.settings.exercise.get("minutes", 10) * 60}
        log_decision(self.hass, self.store, "Summer exercise started", "Each loop moves in turn for 10 min")
        await self.evaluate("exercise")

    def _exercise_due(self, now: float) -> bool:
        ex = self.store.config.settings.exercise
        if not ex.get("enabled") or self.heating_season or self.exercise is not None:
            return False
        local = dt_util.as_local(dt_util.utc_from_timestamp(now))
        if local.weekday() != ex.get("weekday", 6) or local.hour != ex.get("hour", 11):
            return False
        return self.store.exercise_last is None or now - self.store.exercise_last > 23 * 3600

    # ---- the pass -----------------------------------------------------------

    async def evaluate(self, reason: str) -> None:
        if self._stopped:
            return
        async with self._lock:
            try:
                await self._evaluate()
            except Exception:  # never let one bad pass stop the manifold
                _LOGGER.exception("Underfloor heating evaluation failed (%s)", reason)

    def _area_demands(self, built: Built, now: float) -> tuple[dict[str, Demand], set[str], set[str]]:
        """Every decider's demand for this pass, which of them this module decides itself (own), and
        which are waiting for a reading (pending).

        An area on its own sensor asks for heat below its target. A reading missing or not reported
        for 90 min is no reading; until then the last demand holds. A kept-warm area always asks.
        A following area mirrors the demand of the area it follows."""
        store, cfg = self.store, built.config
        own, pending = set(built.keep_warm), set()
        for rid, target in built.targets.items():
            state = self.hass.states.get(cfg.rooms[rid].sensor)
            reading, reported = _float(state), None
            if reading is not None:
                reported = (getattr(state, "last_reported", None) or state.last_updated).timestamp()
                if now - reported > SENSOR_STALE_S:
                    reading = None
            prev = self.demands.get(rid)
            got = sensor_demand(bool(prev and prev.demand), bool(prev and prev.frost), reading, target)
            if got is not None:
                self.demands[rid] = Demand(rid, got[0], reading, target, False, got[1], now)
                store.sensor_seen[rid] = reported
                own.add(rid)
            elif prev is not None and now - store.sensor_seen.get(rid, 0) <= SENSOR_STALE_S:
                self.demands[rid] = replace(prev, at=now)  # a short gap: the last demand holds
                own.add(rid)
            else:
                self.demands.pop(rid, None)
                pending.add(rid)
        # Areas no longer heated forget their demands.
        for rid in [r for r in self.demands if r.startswith(PREFIX) and r not in built.targets]:
            del self.demands[rid]
        for rid in [r for r in store.sensor_seen if r not in built.targets]:
            del store.sensor_seen[rid]
        for rid in [r for r in store.rooms if r.startswith(PREFIX) and r not in cfg.rooms]:
            del store.rooms[rid]
        demands = {**self.demands, **{rid: Demand(rid, True, None, None, False, False, now) for rid in built.keep_warm}}
        for rid, src in built.follows.items():
            d = demands.get(src)
            if d is not None:
                demands[rid] = replace(d, room=rid, window_open=False, window_since=None)
            if src in own:
                own.add(rid)
            if src in pending:
                pending.add(rid)
        return demands, own, pending

    async def _evaluate(self) -> None:
        hass, store = self.hass, self.store
        built = self.built(counting=True)
        self.last_built = built
        cfg, s = built.config, store.config.settings
        now = self._now()
        today = dt_util.as_local(dt_util.utc_from_timestamp(now)).date().isoformat()
        self.supply = _float(hass.states.get(cfg.supply))
        self.ret = _float(hass.states.get(cfg.ret))

        guard = next_guard(store.guard, self.supply, s.guard_warn, s.guard_cut, now, GUARD_RECOVER_S)
        if guard.state != store.guard.state:
            if guard.state == "cut":
                log_decision(hass, store, "Every loop closed", f"Supply above {s.guard_cut:g} °C: the mixing valve is probably stuck open")
            elif store.guard.state == "cut":
                log_decision(hass, store, "Supply guard lifted", f"Supply under {s.guard_warn:g} °C for 10 min")
        store.guard = guard

        self.heating_season = self._season()
        rt_linked = "room_thermostat" in store.links
        surface = {rid: _float(hass.states.get(r.floor_sensor)) for rid, r in cfg.rooms.items() if r.floor_sensor}
        demands, own, pending = self._area_demands(built, now)
        self.pass_demands = demands
        wants, store.rooms, room_reasons = room_logic.room_wants(cfg, demands, store.rooms, now, today, built.keep_warm)
        for n, loop in cfg.loops.items():
            if loop.rooms and set(loop.rooms) <= built.keep_warm and n in room_reasons:
                room_reasons[n] = f"{cfg.rooms[loop.rooms[0]].name} kept warm all season"
        windows: dict[str, float] = {}
        loop_surface = None
        if built.surfaces:  # with areas: floor and window sensors are the areas' (or a loop's old rooms')
            for rid, sensors in built.windows.items():
                for w in sensors:
                    st_w = hass.states.get(w)
                    if st_w is not None and st_w.state == "on":
                        windows[rid] = min(windows.get(rid, math.inf), st_w.last_changed.timestamp())
            loop_surface = {n: [(name, _float(hass.states.get(sensor)), limit) for name, sensor, limit in built.surfaces.get(n, [])]
                            for n in cfg.loops}
        else:
            for rid, room in cfg.rooms.items():
                st_w = hass.states.get(room.window_sensor) if room.window_sensor else None
                if st_w is not None and st_w.state == "on":
                    windows[rid] = st_w.last_changed.timestamp()
        inputs = Inputs(now, self.supply, self.heating_season, rt_linked, demands, surface, wants, room_reasons,
                        windows, loop_surface)

        # Hand-over: a loop Room Thermostat can now control is held where it is until Auto.
        heard = store.heard | {f for f, src in built.follows.items() if src in store.heard}
        ctl = {n: controllable(n, cfg, inputs, heard) or bool(set(cfg.loops[n].rooms) & own) for n in cfg.loops}
        # A loop whose only decider is waiting for a reading is left as it is: no mode change, no hold.
        waiting = {n for n in cfg.loops if not ctl[n] and set(cfg.loops[n].rooms) & pending}
        for n, st in store.loops.items():
            if n in waiting:
                continue
            if ctl[n] and st.mode == "manual":
                store.loops[n] = replace(st, mode="auto", hold=st.open)
                kept = set(cfg.loops[n].rooms) <= built.keep_warm
                by = ("can be kept warm all season" if kept else "can follow its areas" if set(cfg.loops[n].rooms) & own
                      else "can follow Room Thermostat")
                log_decision(hass, store, f"{cfg.loops[n].name} {by}",
                             "Held where it is until you choose Auto")
            elif not ctl[n] and st.mode == "auto":
                store.loops[n] = replace(st, mode="manual", hold=st.open if st.hold is None else st.hold)
        self.controllable = {n: ctl[n] or (n in waiting and store.loops[n].mode == "auto") for n in cfg.loops}

        # A waiting loop still in Auto: the surface limit, the season and the window pause still apply;
        # past them it is kept as it is (no room logic).
        missing = {}
        for n in waiting:
            rid = next(r for r in cfg.loops[n].rooms if r in pending)
            src = built.follows.get(rid, rid)
            sensor = cfg.rooms[src].sensor if src in cfg.rooms else None
            missing[n] = (sensor or "its area's sensor", store.sensor_seen.get(src),
                          store.loops[n].mode == "auto" and store.loops[n].hold is None)  # not set or held by hand
            if store.loops[n].mode == "auto":
                wants[n] = None
        decide_ctl = {n: ctl[n] or (n in waiting and store.loops[n].mode == "auto") for n in cfg.loops}
        verdicts = decide(cfg, store.loops, guard, inputs, decide_ctl)
        for n in waiting:
            v = verdicts[n]
            if v.rule == "keep":
                verdicts[n] = Verdict(v.open, f"No reading from {missing[n][0]} · kept as it is", "keep", v.surface_closed)
        verdicts = self._apply_exercise(verdicts, now, guard)
        if self.override is not None and self.override_until is not None and now >= self.override_until:
            self.override = None
            self.override_since = self.override_until = None
            self.pump_hold = None
            log_decision(hass, store, "Setup left open: loops back", "Nothing happened in Setup for 30 min")
        if self.override is not None and guard.state != "cut":
            verdicts = {n: v if v.rule == "frost" else Verdict(self.override.get(n, False), "Setup · calibrating flow", v.rule, v.surface_closed)
                        for n, v in verdicts.items()}
        self.verdicts = verdicts

        for n, loop in cfg.loops.items():
            await self._apply(n, verdicts[n], now)

        self._update_valves(now)
        await self._pump(now)
        await self._floor_minimum(now, guard)
        self._accumulate(now, today)
        self.problems = diagnostics.evaluate(
            now, cfg, self.supply, guard, self.valves, self.unknown_since, verdicts, store.loops, self.controllable, rt_linked,
            self._plug_power_on(), store.last_opened, self.override is not None)
        for sensor in sorted({m[0] for m in missing.values()}):
            seen = next(m[1] for m in missing.values() if m[0] == sensor)
            auto = any(m[2] for m in missing.values() if m[0] == sensor)
            gone = f" for {int((now - seen) // 3600)} h" if seen else ""
            if auto:
                self.problems.append(diagnostics.Problem(
                    "sensor_missing", "warning", f"No reading from {sensor}{gone} · loop kept as it is",
                    "The area's own sensor has not reported for over 90 min, so its loop keeps its valve as it is. "
                    "The surface limit, the season, the window pause and the supply guard still apply."))
            else:
                self.problems.append(diagnostics.Problem(
                    "sensor_missing", "warning", f"No reading from {sensor}{gone}",
                    "The area's own sensor has not reported for over 90 min. Its loop is set by hand."))
        lost = lost_floor_sensors(store.config, built)
        if lost and s.surface_limit:
            self.problems.append(diagnostics.Problem(
                "floor_sensor_unused", "warning", "A floor sensor no longer limits any loop",
                f"{', '.join(lost)} limited the floor surface of an old room. Give it to an area in Settings → Floor surface limit."))
        store.schedule_save()
        async_dispatcher_send(hass, SIGNAL_UPDATE)

    def _apply_exercise(self, verdicts: dict[int, Verdict], now: float, guard: Guard) -> dict[int, Verdict]:
        if self.exercise is None and self._exercise_due(now):
            order = sorted(self.store.config.loops)
            self.exercise = {"order": order, "i": 0, "until": now + self.store.config.settings.exercise.get("minutes", 10) * 60}
        ex = self.exercise
        if ex is None:
            return verdicts
        if now >= ex["until"]:
            ex["i"] += 1
            ex["until"] = now + self.store.config.settings.exercise.get("minutes", 10) * 60
            if ex["i"] >= len(ex["order"]):
                self.exercise = None
                self.store.exercise_last = now
                log_decision(self.hass, self.store, "Summer exercise done", f"All {len(ex['order'])} loops moved")
                return verdicts
        if guard.state == "cut":
            return verdicts
        n = ex["order"][ex["i"]]
        out = dict(verdicts)
        v = verdicts[n]
        out[n] = Verdict(not v.open, "Summer exercise · moved for 10 min", v.rule, v.surface_closed)
        return out

    async def _apply(self, n: int, v: Verdict, now: float) -> None:
        cfg, store = self.store.config, self.store
        loop = cfg.loops[n]
        st = store.loops[n]
        # Setup and the exercise move the valve, never the loop's own state, so a
        # hand-over, a hold or a minimum time never sees a temporary position.
        transient = v.reason.startswith(("Summer exercise", "Setup"))
        changed = v.open != st.open and not transient
        if changed:
            log_decision(self.hass, store, f"{loop.name} {'opened' if v.open else 'closed'}", v.reason, n, v.open)
            store.loops[n] = replace(st, open=v.open, changed_at=now, surface_closed=v.surface_closed)
            if v.open:
                store.last_opened[n] = now
        elif not transient and v.surface_closed != st.surface_closed:
            store.loops[n] = replace(st, surface_closed=v.surface_closed)
        desired = relay_on(v.open, loop.valve_type)
        actual = self._relay(n)
        track = self.tracks.get(n, ValveTrack(None, None, None))
        if actual is None:
            if changed or track.sent_open != v.open:
                self.tracks[n] = ValveTrack(v.open, now, None)
            return
        if actual == desired:
            self.tracks[n] = ValveTrack(v.open, now if changed else track.sent_at, None)
            return
        if changed or track.sent_open != v.open or track.sent_open is None:
            await self._write(n, desired, now)
            self.tracks[n] = replace(self.tracks[n], sent_open=v.open, sent_at=now)
            return
        mismatch = track.mismatch_since if track.mismatch_since is not None else now
        self.tracks[n] = replace(track, mismatch_since=mismatch)
        if needs_resend(self.tracks[n], actual, loop.valve_type, now, MISMATCH_S, self.last_resend.get(n)):
            await self._write(n, desired, now)

    async def _write(self, n: int, on: bool, now: float) -> None:
        loop = self.store.config.loops[n]
        self.last_resend[n] = now
        open_ = relay_means_open(on, loop.valve_type)
        self.recent[n] = [(o, t) for o, t in self.recent.get(n, []) if now - t <= OWN_REPORT_S] + [(open_, now)]
        prev = self.tracks.get(n, ValveTrack(None, None, None))
        # Record what we send before sending, so our own state change is not "outside".
        self.tracks[n] = ValveTrack(open_, now, prev.mismatch_since if prev.sent_open == open_ else None)
        try:
            await self.hass.services.async_call("switch", "turn_on" if on else "turn_off",
                                                {"entity_id": loop.relay}, blocking=True)
        except Exception as err:  # the relay may be gone; the next pass tries again
            _LOGGER.warning("Could not write %s: %s", loop.relay, err)

    def _update_valves(self, now: float) -> None:
        cfg, s = self.store.config, self.store.config.settings
        before = set(self.valves.values())
        for n, loop in cfg.loops.items():
            state = reported(self.tracks.get(n, ValveTrack(None, None, None)), self._relay(n), loop.valve_type,
                             now, s.actuator_s, MISMATCH_S)
            self.valves[n] = state
            if state == "unknown":
                self.unknown_since[n] = self.unknown_since.get(n) or now
            else:
                self.unknown_since[n] = None
        after = set(self.valves.values())
        running = {"open", "opening", "unknown"}  # an unknown valve may well be open: keep the water moving
        any_open = bool(after & running)
        if any_open and not (before & running):
            self.opened_at = now
        if not any_open:
            self.opened_at = None
            if not after & {"closing"} and (before & {"open", "opening", "closing"} or self.all_closed_at is None):
                if before & {"open", "opening", "closing"}:
                    self.all_closed_at = now

    def _plug_power_on(self) -> str | None:
        plug = self.store.config.settings.pump_plug
        if not plug:
            return None
        if "." not in plug:
            return None
        state = self.hass.states.get(f"select.{plug.split('.', 1)[1]}_power_on_behavior")
        return state.state if state is not None else None

    async def _pump(self, now: float) -> None:
        s = self.store.config.settings
        want = pump_wanted(self.valves, self.opened_at, self.all_closed_at, now, s.pump_start_s, s.pump_stop_s,
                           self.exercise is not None)
        if self.pump_hold is not None and self.override is not None:
            want = self.pump_hold
        if not s.pump_plug:
            self.pump_on = None
            return
        state = self.hass.states.get(s.pump_plug)
        self.pump_on = state is not None and state.state == "on"
        if state is None or state.state not in ("on", "off") or self.pump_on == want:
            return
        try:
            await self.hass.services.async_call("switch", "turn_on" if want else "turn_off",
                                                {"entity_id": s.pump_plug}, blocking=True)
        except Exception as err:  # a plug that refuses must not stop the pass
            _LOGGER.warning("Could not switch the pump plug %s: %s", s.pump_plug, err)
            return
        self.pump_on = want

    # ---- how warm the floor asks the boiler to be (asking.py) -------------

    def asked_flow(self) -> float:
        s = self.store.config.settings
        if s.ask_mode == "fixed":
            return fixed_ask(s)
        if self.ask_check is not None:
            return self.ask_check["plan"][self.ask_check["i"]]
        decision = self.store.ask.get("decision")
        if decision:
            return decision["flow"]
        return min(max(floor_minimum(s), s.mixing + 1), s.ask_max)

    @callback
    def _ask_soon(self, _now=None) -> None:
        self.background(self.work_out_ask(), "work out the floor request")

    @callback
    def background(self, coro, name: str) -> None:
        """Cancelled when the entry unloads, so nothing runs on a stopped coordinator."""
        if self._stopped:
            coro.close()
            return
        self.entry.async_create_background_task(self.hass, coro, f"underfloor_heating {name}")

    async def _ask_daily(self, _now) -> None:
        await self.work_out_ask()

    def _ask_ids(self) -> dict[str, str]:
        cfg = self.store.config
        ids = {"supply": cfg.supply}
        if cfg.settings.pump_plug:
            ids["pump"] = cfg.settings.pump_plug
        boilers: list = []
        for entry in er.async_get(self.hass).entities.values():
            if entry.platform == "ebus_boiler" and entry.unique_id.endswith("_flow_request"):
                boilers.append(entry)
            elif entry.platform == DOMAIN and entry.config_entry_id == self.entry.entry_id:
                for n in cfg.loops:
                    if entry.unique_id == f"{self.entry.entry_id}_loop_{n}_valve":
                        ids[f"v{n}"] = entry.entity_id
        # The linked boiler's request; unlinked, the only one there is. Never a guess among several.
        link = self.store.links.get("ebus_boiler")
        if link is not None:
            boilers = [b for b in boilers if b.unique_id == f"{link.entry_id}_flow_request"]
        if len(boilers) == 1:
            ids["asked"] = boilers[0].entity_id
        return ids

    async def work_out_ask(self) -> None:
        """Average the floor water per temperature the boiler was asked, and choose."""
        if self._stopped:
            return
        s = self.store.config.settings
        now = self._now()
        start = max(now - s.ask_days * 86400, self.store.ask.get("since") or 0)
        levels = []
        ids = self._ask_ids()
        if "asked" in ids:
            try:
                raw = await raw_series(self.hass, ids, dt_util.utc_from_timestamp(start), dt_util.utc_from_timestamp(now))
            except Exception as err:  # the recorder may be busy or still starting
                _LOGGER.warning("Could not read the recorder to work out the floor's request: %s", err)
                raw = {}
            if raw:
                levels = levels_from(numbers(raw.get("asked", [])), numbers(raw.get("supply", [])),
                                     any_open([raw.get(f"v{n}", []) for n in sorted(self.store.config.loops)]),
                                     flags(raw["pump"]) if "pump" in raw else None, start, now)
        if self._stopped:
            return
        old = (self.store.ask.get("decision") or {}).get("flow")
        decision = work_out(levels, s.mixing, floor_minimum(s), s.ask_max, previous=old)
        self.store.ask.update({"levels": [asdict(lv) for lv in levels], "decision": asdict(decision),
                               "computed_at": now, "start": start})
        if old != decision.flow and s.ask_mode == "auto" and self.ask_check is None:
            log_decision(self.hass, self.store, f"Floor asks the boiler for {decision.flow:g} °C",
                         {"worked_out": "Lowest temperature that gives the warmest floor water",
                          "rising": "Floor water still getting warmer at the highest temperature seen",
                          "collecting": "Not enough data yet: the starting point",
                          "valve_limit": "The mixing valve is the limit"}[decision.state])
        self.store.schedule_save()
        await self.evaluate("floor request worked out")

    async def start_check(self) -> bool:
        s = self.store.config.settings
        if s.ask_mode == "fixed" or self.ask_check is not None:
            return False
        now = self._now()
        plan = check_plan(self.asked_flow(), s.mixing, s.ask_max)
        self.ask_check = {"plan": plan, "i": 0, "held": 0.0, "last": now, "started": now,
                          "calm_from": now + SETTLE_S, "open": False, "counting": False}
        log_decision(self.hass, self.store, "Check started",
                     f"Asking {', '.join(f'{v:g}' for v in plan)} °C in turn, {CHECK_STEP_S // 60} min each")
        await self.evaluate("check started")
        return True

    async def stop_check(self, finished: bool = False) -> None:
        if self.ask_check is None:
            return
        self.ask_check = None
        log_decision(self.hass, self.store, "Check finished" if finished else "Check stopped",
                     "Working the temperature out again" if finished else "Back to the worked-out temperature")
        if finished:
            await self.work_out_ask()
        else:
            await self.evaluate("check stopped")

    def _advance_check(self, now: float) -> None:
        """Count the time since the last pass the way the working-out does (asking.levels_from):
        the floor asking this step's value, a loop open, the pump on if there is a plug, and
        5 min after the asked value changed or a loop opened."""
        c = self.ask_check
        if c is None:
            return
        lo = max(c["last"], c["calm_from"], now - 120)
        if c["counting"] and now > lo:
            c["held"] += now - lo
        c["last"] = now
        if c["held"] >= CHECK_STEP_S:
            c["i"] += 1
            c["held"] = 0.0
            c["calm_from"] = now + SETTLE_S  # the asked value changes now
            if c["i"] >= len(c["plan"]):
                c["i"] = len(c["plan"]) - 1
                self.background(self.stop_check(finished=True), "finish the check")

    def _check_state(self, now: float) -> None:
        """What holds from this pass until the next: does it count towards the step?"""
        c = self.ask_check
        if c is None:
            return
        is_open = any(v == "open" for v in self.valves.values())
        if is_open and not c["open"]:
            c["calm_from"] = max(c["calm_from"], now + SETTLE_S)
        c["open"] = is_open
        pump_ok = not self.store.config.settings.pump_plug or self.pump_on is True
        c["counting"] = (is_open and pump_ok and self.exercise is None and self.request_at is not None
                         and self.request_flow == c["plan"][c["i"]])

    def check_info(self) -> dict[str, Any] | None:
        c = self.ask_check
        if c is None:
            return None
        left = (len(c["plan"]) - c["i"]) * CHECK_STEP_S - c["held"]
        return {"plan": c["plan"], "step": c["i"], "step_s": CHECK_STEP_S, "held": c["held"],
                "started": c["started"], "step_ends": self._now() + CHECK_STEP_S - c["held"],
                "ends": self._now() + left}

    async def _floor_minimum(self, now: float, guard: Guard) -> None:
        self._advance_check(now)
        try:
            await self._ask_boiler(now, guard)
        finally:
            self._check_state(now)

    async def _ask_boiler(self, now: float, guard: Guard) -> None:
        store = self.store
        if "ebus_boiler" not in store.links or not self.hass.services.has_service("ebus_boiler", "request_heat"):
            self.request_at = None
            return
        open_loops = [n for n, v in self.verdicts.items() if v.open]
        want = bool(open_loops) and self.heating_season and guard.state != "cut"
        flow = self.asked_flow()
        if want:
            if self.request_at is None or now - self.request_at >= RENEW_S - 1 or flow != self.request_flow:
                k = len(open_loops)
                reason = f"{k} {'loop' if k == 1 else 'loops'} open"
                if self.ask_check is not None:
                    reason += f" · check step {self.ask_check['i'] + 1} of {len(self.ask_check['plan'])}"
                await self._call("request_heat", {
                    "source": FLOOR_SOURCE, "kind": "fixed", "flow": flow,
                    "label": FLOOR_LABEL, "reason": reason, "ttl": REQUEST_TTL})
                self.request_at = now
                self.request_flow = flow
        elif self.request_at is not None:
            # Cleared only once the boiler has it: a refused or failed cancel is tried again on the
            # next tick, or the request it would end is simply sent again.
            if await self._call("cancel_heat", {"source": FLOOR_SOURCE}):
                self.request_at = None
                self.request_flow = None

    async def _call(self, service: str, data: dict) -> bool:
        """True once the boiler has it."""
        try:
            await self.hass.services.async_call("ebus_boiler", service, data, blocking=True)
        except Exception as err:
            _LOGGER.warning("Boiler %s failed: %s", service, err)
            return False
        if service == "request_heat":
            self.boiler_ok_at = self._now()
        return True

    def flows(self) -> dict[int, float]:
        open_loops = [n for n, v in self.valves.items() if v in ("open", "opening")]
        out = {}
        for n in open_loops:
            f = loop_flow(self.store.config.settings, len(open_loops), self.pump_on)
            if f is not None:
                out[n] = f
        return out

    def heat(self) -> float | None:
        flows = self.flows()
        if not flows:
            return 0.0 if not any(v in ("open", "opening") for v in self.valves.values()) else None
        return heat_kw(flows, self.supply, self.ret)

    def _accumulate(self, now: float, today: str) -> None:
        if self.last_acc is None:
            self.last_acc = now
            return
        dt = min(max(now - self.last_acc, 0), 120)
        self.last_acc = now
        if dt <= 0:
            return
        day = self.store.days.get(today) or DayStats(today)
        open_loops = {n for n, v in self.valves.items() if v in ("open", "opening")}
        self.store.put_day(accumulate(day, dt, open_loops, bool(self.pump_on), self.heat()))

    # ---- what the page and entities read ---------------------------------

    def status(self) -> str:
        if self.store.guard.state == "cut":
            return "Guard"
        if not self.heating_season:
            return "Summer"
        return "Heating" if any(v in ("open", "opening") for v in self.valves.values()) else "Idle"

    def shares(self) -> dict[int, int]:
        return shares(self.flows())
