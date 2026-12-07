"""The page's API: the live manifold, history, settings, setup steps and links. Admin only."""

from __future__ import annotations

import math
import re
from dataclasses import asdict, replace
from datetime import date, datetime, timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from awesomeversion import AwesomeVersion

from .const import AREAS_FROM, DOMAIN, MIN_VERSIONS, MODULE_NAMES, SIGNAL_UPDATE
from .areas import AreaInvalid, check as check_areas, rt_owner, settle as settle_areas, suggest
from .history import chart_for_period, local_range
from .model import (
    Config,
    Room,
    Settings,
    Shared,
    area_mode,
    calibrated,
    default_surface,
    fixed_ask,
    shared_loops,
)
from .rooms import shared_wants
from .services import own_version, unlink
from .store import Link

def _runtime(hass):
    from . import runtime_of

    return runtime_of(hass)


def _float(state) -> float | None:
    if state is None or state.state in ("unknown", "unavailable", ""):
        return None
    try:
        return float(state.state)
    except ValueError:
        return None


def _by_unique_suffix(hass: HomeAssistant, platform: str, suffix: str):
    for entry in er.async_get(hass).entities.values():
        if entry.platform == platform and entry.unique_id.endswith(f"_{suffix}"):
            return hass.states.get(entry.entity_id)
    return None


def room_info(hass: HomeAssistant, cfg: Config, linked: bool, targets: dict[str, float] | None = None) -> dict[str, dict]:
    """Every room the module can map: Room Thermostat's (while linked) and its own."""
    out: dict[str, dict] = {}
    if linked:
        for entry in er.async_get(hass).entities.values():
            if entry.platform != "room_thermostat" or entry.domain != "climate":
                continue
            state = hass.states.get(entry.entity_id)
            if state is None:
                continue
            a = state.attributes
            out[entry.unique_id] = {"id": entry.unique_id, "name": a.get("friendly_name") or entry.unique_id,
                                    "source": "rt", "temperature": a.get("current_temperature"),
                                    "target": a.get("temperature", a.get("target_temp_low")),
                                    "action": a.get("hvac_action")}
    for rid, room in cfg.rooms.items():
        if rid in out:
            out[rid]["surface_max"] = room.surface_max
            out[rid]["floor_sensor"] = room.floor_sensor
            continue
        out[rid] = {"id": rid, "name": room.name, "source": room.source, "sensor": room.sensor,
                    "temperature": _float(hass.states.get(room.sensor)) if room.sensor else None,
                    "target": (targets or {}).get(rid), "action": None, "surface_max": room.surface_max,
                    "floor_sensor": room.floor_sensor}
    return out


_LABELS = {"ask_want": "Floor water wanted", "ask_close": "Close enough", "ask_start": "Start at",
           "ask_min": "Never ask less than", "ask_max": "Never ask more than", "ask_step": "Step",
           "ask_check_s": "Check every", "ask_down_checks": "Step down after"}


def ask_payload(store, c) -> dict[str, Any]:
    s = store.config.settings
    return {"mode": s.ask_mode, "flow": c.asked_flow(), "fixed": fixed_ask(s), "mixing": s.mixing,
            "adaptive": c.ad_info()}


def now_payload(hass: HomeAssistant) -> dict[str, Any]:
    runtime = _runtime(hass)
    store, c = runtime.store, runtime.coordinator
    built = c.built()
    cfg, s = built.config, store.config.settings
    names = c.area_names()
    now = dt_util.utcnow().timestamp()
    rt_linked = "room_thermostat" in store.links
    rooms = room_info(hass, cfg, rt_linked, built.targets)
    flows, shares = c.flows(), c.shares()
    shared = {}
    for n in shared_loops(cfg):
        members = [cfg.rooms[r] for r in cfg.loops[n].rooms if r in cfg.rooms]
        sh = cfg.shared.get(n) or Shared(n)
        _want, why, opener, closer = shared_wants(sh, members, c.pass_demands or c.demands, now, built.keep_warm)
        shared[str(n)] = {"roles": sh.roles, "opener": opener, "closer": closer, "margin": sh.margin, "why": why,
                          "chosen_opener": sh.opener, "chosen_closer": sh.closer}
    loops = []
    for n, loop in sorted(cfg.loops.items()):
        st = store.loops.get(n)
        v = c.verdicts.get(n)
        role = {}
        if str(n) in shared:
            role = {shared[str(n)]["opener"]: "opens", shared[str(n)]["closer"]: "closes"}
        loops.append({
            "n": n, "name": loop.name, "valve_type": loop.valve_type, "relay": loop.relay,
            "always_open": loop.always_open,
            "rooms": [{**rooms.get(r, {"id": r, "name": r}), "role": role.get(r)} for r in loop.rooms],
            "areas": [{"id": a, "name": names.get(a, a), "decided_by": d.payload()} for a, d in built.areas.get(n, [])],
            "valve": c.valves.get(n, "unknown"), "wanted": None if v is None else v.open,
            "reason": None if v is None else v.reason, "rule": None if v is None else v.rule,
            "checks": [] if v is None else [asdict(x) for x in v.checks],
            "until": None if v is None else v.until,
            "mode": st.mode if st else "manual", "hold": st.hold if st else None,
            "controllable": bool(c.controllable.get(n)), "changed_at": st.changed_at if st else None,
            "flow": flows.get(n), "share": shares.get(n),
            "unknown_since": c.unknown_since.get(n),
        })
    boiler: dict[str, Any] = {"linked": "ebus_boiler" in store.links}
    if boiler["linked"]:
        status = _by_unique_suffix(hass, "ebus_boiler", "status_code")
        boiler.update({
            "flow": _float(_by_unique_suffix(hass, "ebus_boiler", "flow_temperature")),
            "flame": (st.state == "on") if (st := _by_unique_suffix(hass, "ebus_boiler", "flame")) else None,
            "status": status.state if status else None,
            "status_label": status.attributes.get("label") if status else None,
        })
    ex = s.exercise
    return {
        "status": c.status(), "season": c.heating_season, "guard": asdict(store.guard),
        "manifold": {"supply": c.supply, "return": c.ret,
                     "delta": round(c.supply - c.ret, 1) if c.supply is not None and c.ret is not None else None,
                     "heat_kw": c.heat(), "mixing": s.mixing, "warn": s.guard_warn, "cut": s.guard_cut},
        "pump": {"plug": s.pump_plug, "on": c.pump_on, "speed": s.pump_speed, "start_s": s.pump_start_s,
                 "power_on": c._plug_power_on()},
        "problems": [asdict(p) for p in c.problems],
        "loops": loops, "shared": shared, "applied": c.applied, "rooms": list(rooms.values()), "area_mode": area_mode(store.config),
        "boiler": boiler,
        "floor_minimum": {"flow": c.asked_flow(), "sent": c.request_at is not None},
        "ask": ask_payload(store, c),
        "links": {d: asdict(link) for d, link in store.links.items()},
        "exercise": {**ex, "last": store.exercise_last, "running": c.exercise is not None},
        "setup": {k: v for k, v in store.setup.items() if k != "hardware_from_flow"},
        "settings": asdict(s),
        "calibrated": calibrated(s),
        "isolated": ("all" if c.override and all(c.override.values())
                     else next((n for n, o in (c.override or {}).items() if o), None)),
        "isolated_since": c.override_since,
    }


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/subscribe"})
@websocket_api.async_response
async def ws_subscribe(hass, connection, msg) -> None:
    @callback
    def push() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], now_payload(hass)))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(hass, SIGNAL_UPDATE, push)
    connection.send_result(msg["id"])
    push()


def _iso(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as err:
        raise vol.Invalid(f"{value!r} is not a date (YYYY-MM-DD)") from err


def _day_or_moment(value):
    """A period's edge: a day (YYYY-MM-DD, whole local days) or a moment (seconds since the epoch)."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if not math.isfinite(value):
            raise vol.Invalid("not a moment")
        return float(value)
    return _iso(value)


def _kpis(days: list) -> dict[str, Any] | None:
    if not days:
        return None
    n = len(days)
    loops = sorted({k for d in days for k in d.open_min})
    kwh = [d.kwh for d in days if d.kwh is not None]
    return {
        "kwh_per_day": round(sum(kwh) / len(kwh), 2) if kwh else None,
        "pump_hours": round(sum(d.pump_min for d in days) / n / 60, 2),
        "open_hours": {str(k): round(sum(d.open_min.get(k, 0) for d in days) / n / 60, 2) for k in loops},
    }


def _timeline(store, start: float, end: float) -> dict[str, list[list[float]]]:
    """Open spans per loop, from the logged valve changes."""
    out: dict[str, list[list[float]]] = {}
    for n in store.config.loops:
        changes = [e for e in store.log if e.loop == n and e.open is not None]
        before = [e for e in changes if e.t < start]
        inside = [e for e in changes if start <= e.t < end]
        if before:
            is_open = before[-1].open
        elif inside:
            is_open = not inside[0].open
        else:
            st = store.loops.get(n)
            is_open = bool(st and st.open)
        spans, since = [], start if is_open else None
        for e in inside:
            if e.open and since is None:
                since = e.t
            elif not e.open and since is not None:
                spans.append([since, e.t])
                since = None
        if since is not None:
            spans.append([since, end])
        out[str(n)] = spans
    return out


SPANS = {"24h": 1, "7d": 7, "30d": 30}
YEAR = timedelta(days=364)  # last year, on the same weekday


def compare_window(kind: str, start: datetime, end: datetime, first: date | None = None,
                   last: date | None = None) -> tuple[datetime, datetime]:
    """The window a chart is compared with, as long as this one, so its buckets line up after a shift.

    A rolling window (no days) moves back by its own length, or by 364 days for last year. A range
    of days moves back by whole local days, so a day starts at midnight in both.
    """
    if first is None or last is None:
        shift = (end - start) if kind == "previous" else YEAR
        return start - shift, end - shift
    days = (last - first).days + 1 if kind == "previous" else YEAR.days
    c_start = dt_util.start_of_local_day(first - timedelta(days=days))
    return c_start, c_start + (end - start)


def _period(msg) -> tuple[date, date, datetime, datetime, bool] | None:
    """What a history or chart question covers: its days, its start and end, and whether it rolls.

    `span` 24h is the last 24 hours up to now; 7d and 30d are that many days up to today; otherwise
    `start` and `end` name the days, or two moments (seconds) a window of hours, which is compared
    as the rolling 24 hours are. Days are Home Assistant's. Raises ValueError for a window that is not one.
    """
    today = dt_util.now().date()
    span = msg.get("span")
    if span == "24h":
        end = dt_util.now().replace(second=0, microsecond=0)
        start = end - timedelta(days=1)
        return dt_util.as_local(start).date(), today, start, end, True
    if span in SPANS:
        first, last = today - timedelta(days=SPANS[span] - 1), today
    elif "start" in msg and "end" in msg:
        a, b = msg["start"], msg["end"]
        if isinstance(a, float) != isinstance(b, float):
            raise ValueError("start and end are both days or both moments")
        if isinstance(a, float):
            now = dt_util.utcnow().timestamp()
            if not a < min(b, now):
                raise ValueError("The window must end after it starts, and start before now")
            start, end = dt_util.utc_from_timestamp(a), dt_util.utc_from_timestamp(min(b, now))
            return dt_util.as_local(start).date(), dt_util.as_local(end).date(), start, end, True
        first, last = sorted((min(a, today), min(b, today)))
    else:
        return None
    start, end = local_range(first, last)
    return first, last, start, end, False


def custom_window(msg, start: datetime, end: datetime, rolling: bool) -> tuple[datetime, datetime]:
    """The window a custom comparison covers, as long as this one so its buckets line up.

    Whole days start at the first day picked. A window of hours is the same clock hours moved back
    whole days, so it ends on the day picked. Raises ValueError when it cannot be had.
    """
    if "compare_start" not in msg or "compare_end" not in msg:
        raise ValueError("A custom comparison needs compare_start and compare_end")
    if rolling:
        last_day = dt_util.as_local(end - timedelta(microseconds=1)).date()
        days = (last_day - msg["compare_end"]).days
        if days < 1:
            raise ValueError("A custom comparison for hours needs a day before the one they end on")
        return start - timedelta(days=days), end - timedelta(days=days)
    b0 = dt_util.start_of_local_day(min(msg["compare_start"], msg["compare_end"]))
    return b0, b0 + (end - start)


def _day(d) -> dict[str, Any]:
    return {"date": d.date, "open_min": {str(k): v for k, v in d.open_min.items()}, "pump_min": d.pump_min, "kwh": d.kwh}


_RANGE = {
    vol.Optional("span"): vol.In(list(SPANS)),
    vol.Optional("start"): _day_or_moment, vol.Optional("end"): _day_or_moment,
}


def _asked_period(connection, msg, refusal: str):
    """The period asked for, or None with the refusal sent."""
    try:
        period = _period(msg)
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return None
    if period is None:
        connection.send_error(msg["id"], "invalid_format", refusal)
    return period


@websocket_api.require_admin
@websocket_api.websocket_command({
    vol.Required("type"): "underfloor_heating/history",
    **_RANGE,
    vol.Optional("compare"): vol.Any(None, vol.In(["previous", "last_year", "custom", "none"])),
    vol.Optional("compare_start"): _iso, vol.Optional("compare_end"): _iso,
})
@websocket_api.async_response
async def ws_history(hass, connection, msg) -> None:
    store = _runtime(hass).store
    today = dt_util.now().date()
    period = _asked_period(connection, msg, "Ask for a span, or a start and an end day")
    if period is None:
        return
    start, end, t0, t1, rolling = period
    compare = msg.get("compare", "previous") or "none"
    if compare in ("previous", "last_year"):
        b0, b1 = compare_window(compare, t0, t1, *(() if rolling else (start, end)))
        if rolling:  # the days the earlier 24 hours touch
            base = (dt_util.as_local(b0).date(), dt_util.as_local(b1).date())
        else:
            shift = timedelta(days=(end - start).days + 1) if compare == "previous" else YEAR
            base = (start - shift, end - shift)
    elif compare == "custom":
        try:
            b0, b1 = custom_window(msg, t0, t1, rolling)
        except ValueError as err:
            connection.send_error(msg["id"], "invalid_format", str(err))
            return
        if rolling:  # the days the earlier hours touch
            base = (dt_util.as_local(b0).date(), dt_util.as_local(b1).date())
        else:
            base = tuple(sorted((min(msg["compare_start"], today), min(msg["compare_end"], today))))
    else:
        compare, base, b0, b1 = "none", None, None, None

    def days_in(a: date, b: date) -> list:
        return [store.days[k] for k in sorted(store.days) if a.isoformat() <= k <= b.isoformat()]

    current = days_in(start, end)
    base_days = days_in(*base) if base else []
    connection.send_result(msg["id"], {
        "range": [start.isoformat(), end.isoformat()], "compare": compare, "span": msg.get("span"),
        "base_range": [base[0].isoformat(), base[1].isoformat()] if base else None,
        "days": [_day(d) for d in current],
        "kpis": _kpis(current) or {"kwh_per_day": None, "pump_hours": 0, "open_hours": {}},
        "base_kpis": _kpis(base_days) if base else None,
        # The earlier days one for one with this period's, and when each loop was open then.
        "base_days": [_day(d) for d in base_days],
        "base_timeline": _timeline(store, b0.timestamp(), b1.timestamp()) if base else None,
        "base_start_t": b0.timestamp() if base else None, "base_end_t": b1.timestamp() if base else None,
        "log": [asdict(e) for e in store.log if t0.timestamp() <= e.t <= t1.timestamp()],
        "timeline": _timeline(store, t0.timestamp(), t1.timestamp()),
        "start_t": t0.timestamp(), "end_t": t1.timestamp(),
        "first_day": min(store.days) if store.days else None,
    })


async def _compared(hass, ids, kind, start, end, first=None, last=None, msg=None) -> dict[str, Any] | None:
    """The earlier window's points, on as many buckets of the same width as this window's."""
    if not kind or kind == "none":
        return None
    if kind == "custom":
        c_start, c_end = custom_window(msg, start, end, first is None)
    else:
        c_start, c_end = compare_window(kind, start, end, first, last)
    points, step = await chart_for_period(hass, ids, c_start, c_end)
    return {"kind": kind, "start": c_start.timestamp(), "end": c_end.timestamp(), "step": step, "points": points}


@websocket_api.require_admin
@websocket_api.websocket_command({
    vol.Required("type"): "underfloor_heating/chart", **_RANGE,
    vol.Optional("compare"): vol.Any(None, vol.In(["previous", "last_year", "custom", "none"])),
    vol.Optional("compare_start"): _iso, vol.Optional("compare_end"): _iso,
})
@websocket_api.async_response
async def ws_chart(hass, connection, msg) -> None:
    runtime = _runtime(hass)
    cfg = runtime.store.config
    period = _asked_period(connection, msg, "Ask for a span, or a start and an end day")
    if period is None:
        return
    first, last, start, end, rolling = period
    ids = {"sup": cfg.supply, "ret": cfg.ret, "pump": cfg.settings.pump_plug}
    try:
        if msg.get("compare") == "custom":
            custom_window(msg, start, end, rolling)
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    points, step = await chart_for_period(hass, ids, start, end)
    compare = await _compared(hass, ids, msg.get("compare"), start, end, *((None, None) if rolling else (first, last)), msg)
    connection.send_result(msg["id"], {"start": start.timestamp(), "end": end.timestamp(), "step": step,
                                       "points": points, "compare": compare})


def _bad(message: str, *path) -> vol.Invalid:
    """A refusal that names its field, so the page can mark it (code invalid:<path>)."""
    return vol.Invalid(message, path=[str(p) for p in path])


def _entity(value, what: str, *path, optional: bool = False) -> None:
    if value is None and optional:
        return
    if not isinstance(value, str) or "." not in value or value.startswith(".") or value.endswith("."):
        raise _bad(f"{what} must be an entity id, like switch.name", *path)


def _validate(raw: dict) -> Config:
    if sorted(str(k) for k in (raw.get("loops") or {})) != [str(n) for n in range(1, 7)]:
        raise vol.Invalid("There must be exactly six loops, numbered 1 to 6")
    try:
        cfg = Config.from_dict(raw)
    except (TypeError, ValueError, KeyError) as err:
        raise vol.Invalid(f"Settings are not readable: {err}") from err
    s = cfg.settings
    defaults = asdict(Settings())
    for field, value in asdict(s).items():
        default = defaults.get(field)
        if isinstance(default, (int, float)) and not isinstance(default, bool):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise _bad(f"{_LABELS.get(field, field)} must be a number", "settings", field)
    _entity(cfg.supply, "The supply sensor", "supply")
    _entity(cfg.ret, "The return sensor", "ret")
    _entity(s.pump_plug, "The pump plug", "settings", "pump_plug", optional=True)
    for n, loop in cfg.loops.items():
        _entity(loop.relay, f"{loop.name}'s relay", "loops", n, "relay")
    for rid, room in cfg.rooms.items():
        _entity(room.floor_sensor, f"{room.name}'s floor sensor", "rooms", rid, "floor_sensor", optional=True)
        _entity(room.sensor, f"{room.name}'s sensor", "rooms", rid, "sensor", optional=True)
        _entity(room.window_sensor, f"{room.name}'s window sensor", "rooms", rid, "window_sensor", optional=True)
    for a, f in cfg.area_settings.items():
        _entity(f.floor_sensor, "The floor sensor", "area_settings", a, "floor_sensor", optional=True)
        _entity(f.window_sensor, "The window sensor", "area_settings", a, "window_sensor", optional=True)
        if isinstance(f.surface_max, bool) or not isinstance(f.surface_max, (int, float)) or not 20 <= f.surface_max <= 35:
            raise _bad("The surface limit must be 20–35 °C", "area_settings", a, "surface_max")
        if isinstance(f.most_open, bool) or not isinstance(f.most_open, int):
            raise _bad("Most loops open at once must be a whole number", "area_settings", a, "most_open")
        if f.order and not 1 <= f.most_open <= len(f.order):
            raise _bad(f"Most loops open at once must be between 1 and {len(f.order)}", "area_settings", a, "most_open")
    for n, loop in cfg.loops.items():
        if not isinstance(loop.areas, list) or not all(isinstance(a, str) for a in loop.areas):
            raise _bad(f"{loop.name}: areas must be a list of area ids", "loops", n, "areas")
    if s.ask_mode not in ("adaptive", "fixed"):
        raise _bad("How to decide must be Adaptive or Fixed", "settings", "ask_mode")

    def num(name: str, lo: float, hi: float, text: str) -> float:
        v = getattr(s, name)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise _bad(text, "settings", name)
        return v

    num("ask_max", s.mixing + 1, 75, f"Never ask more than must be between the mixing valve + 1 ({s.mixing + 1:g} °C) and 75 °C")
    if s.ask_mode == "fixed" and s.ask_fixed is not None:
        num("ask_fixed", s.mixing, s.ask_max, f"The fixed temperature must be between the mixing valve ({s.mixing:g} °C) and {s.ask_max:g} °C")
    num("ask_want", 20, s.guard_warn - 1, f"Floor water wanted must be between 20 and {s.guard_warn - 1:g} °C (1 under the supply warning)")
    num("ask_close", 0.1, 3, "Close enough must be 0.1–3 °C")
    num("ask_min", 20, s.ask_max, f"Never ask less than must be at most Never ask more than ({s.ask_max:g} °C)")
    num("ask_start", s.ask_min, s.ask_max, f"Start at must be between {s.ask_min:g} and {s.ask_max:g} °C")
    num("ask_step", 0.5, 10, "Step must be 0.5–10 °C")
    num("ask_check_s", 300, 7200, "Check every must be 5–120 min")
    if isinstance(s.ask_down_checks, bool) or not isinstance(s.ask_down_checks, int) or not 1 <= s.ask_down_checks <= 6:
        raise _bad("Step down after must be 1–6 checks", "settings", "ask_down_checks")
    if not 1 <= s.floor_margin <= 10:
        raise _bad("The margin above the mixing valve must be 1–10 °C", "settings", "floor_margin")
    if not s.guard_warn > s.mixing:
        raise _bad("The supply warning must be above the mixing valve setting", "settings", "guard_warn")
    if not s.guard_cut > s.guard_warn:
        raise _bad("The cut-off must be above the warning", "settings", "guard_cut")
    for field in ("min_open_s", "min_closed_s", "pump_start_s", "pump_stop_s"):
        if getattr(s, field) < 0:
            raise _bad("Times cannot be negative", "settings", field)
    for rid, room in cfg.rooms.items():
        if isinstance(room.most_open, bool) or not isinstance(room.most_open, int):
            raise _bad(f"{room.name}: most loops open at once must be a whole number", "rooms", rid, "most_open")
        if room.order and not 1 <= room.most_open <= len(room.order):
            raise _bad(f"{room.name}: most loops open at once must be between 1 and {len(room.order)}", "rooms", rid, "most_open")
    for n, loop in cfg.loops.items():
        if loop.valve_type not in ("no", "nc"):
            raise _bad(f"{loop.name}: valve type must be normally open or normally closed", "loops", n, "valve_type")
        if not isinstance(loop.always_open, bool):
            raise _bad(f"{loop.name}: Always open must be on or off", "loops", n, "always_open")
    m = cfg.settings.always_margin
    if isinstance(m, bool) or not isinstance(m, (int, float)) or not 0.1 <= m <= 3:
        raise _bad("Always-open loops close when the room is over its target by 0.1–3 °C", "settings", "always_margin")
    return cfg


def _refusal(err: vol.Invalid) -> tuple[str, str]:
    """(code, message) for send_error: the field rides in the code, the message stays plain."""
    path = ".".join(str(p) for p in (err.path or []))
    return (f"invalid:{path}" if path else "invalid"), err.msg


def normalize_rooms(cfg: Config, known: dict[str, dict]) -> Config:
    """Rooms follow the loops: each room's order lists the loops that heat it, keeping the
    order it had; loops with two or more rooms are shared. Unknown room ids are refused."""
    rooms = dict(cfg.rooms)
    for loop in cfg.loops.values():
        for rid in loop.rooms:
            if rid in rooms:
                continue
            info = known.get(rid)
            if info is None:
                raise vol.Invalid(f"{loop.name} heats {rid}, which is not a room here or in Room Thermostat")
            rooms[rid] = Room(rid, info["name"], info["source"], None, None, default_surface(info["name"]), [], 1)
    for rid, room in list(rooms.items()):
        mine = [m for m, loop in sorted(cfg.loops.items()) if rid in loop.rooms]
        order = [m for m in room.order if m in mine] + [m for m in mine if m not in room.order]
        rooms[rid] = replace(room, order=order, most_open=min(max(room.most_open, 1), max(len(order), 1)))
    shared = {m: cfg.shared.get(m) or Shared(m) for m, loop in cfg.loops.items() if len(loop.rooms) >= 2}
    return replace(cfg, rooms=rooms, shared=shared)


def save_areas_or_rooms(hass: HomeAssistant, cfg: Config) -> Config:
    """With areas: check them and store each decider's floor settings; the old rooms are kept as they
    came, unused, so going back a release still finds them. Without: the old rooms, as before."""
    runtime = _runtime(hass)
    c = runtime.coordinator
    if not area_mode(cfg):
        return normalize_rooms(cfg, room_info(hass, runtime.store.config, "room_thermostat" in runtime.store.links))
    names, rt_rooms = c.area_names(), c.rt_rooms()
    if rt_too_old(hass, runtime.store):
        raise _bad("Update Room Thermostat to 0.24 first, so its rooms keep deciding their floor", "loops")
    try:
        cfg = check_areas(cfg, names, rt_rooms)
    except AreaInvalid as err:
        raise _bad(err.message, *err.path) from err
    return settle_areas(cfg, rt_rooms, names)


def installed_version(hass: HomeAssistant, domain: str) -> str | None:
    """The version of an integration as installed and loaded now, or None."""
    from homeassistant.loader import async_get_loaded_integration

    try:
        version = async_get_loaded_integration(hass, domain).version
    except Exception:  # noqa: BLE001 - not loaded (yet): the caller falls back to the link
        return None
    return str(version) if version else None


def rt_too_old(hass: HomeAssistant, store) -> bool:
    """The link records the version Room Thermostat had when it was made; what counts is the one
    installed now, which an update raises without a new link."""
    link = store.links.get("room_thermostat")
    if link is None:
        return False
    version = installed_version(hass, "room_thermostat") or link.version
    return AwesomeVersion(version) < AwesomeVersion(AREAS_FROM)


def sensor_areas(hass: HomeAssistant) -> dict[str, str]:
    """Temperature sensors and the area each is in (its own, or its device's)."""
    ents, devs = er.async_get(hass), dr.async_get(hass)
    out: dict[str, str] = {}
    for state in hass.states.async_all("sensor"):
        if state.attributes.get("device_class") != "temperature":
            continue
        entry = ents.async_get(state.entity_id)
        if entry is None:
            continue
        area = entry.area_id
        if area is None and entry.device_id and (dev := devs.async_get(entry.device_id)) is not None:
            area = dev.area_id
        if area:
            out[state.entity_id] = area
    return out


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/areas"})
@callback
def ws_areas(hass, connection, msg) -> None:
    """Home Assistant's areas, the Room Thermostat room of each, its temperature sensors and, until
    areas are saved, the areas suggested from the old rooms."""
    runtime = _runtime(hass)
    c, cfg = runtime.coordinator, runtime.store.config
    names, rt_rooms, where = c.area_names(), c.rt_rooms(), sensor_areas(hass)
    areas = []
    for a in sorted(ar.async_get(hass).async_list_areas(), key=lambda x: x.name.lower()):
        room = rt_owner(a.id, rt_rooms)
        areas.append({"id": a.id, "name": a.name, "room": {"id": room.id, "name": room.name} if room else None,
                      "sensors": sorted(e for e, area in where.items() if area == a.id)})
    suggested = suggest(cfg, rt_rooms, names, where)
    empty = {n for n, loop in cfg.loops.items() if not loop.areas}
    if area_mode(cfg):
        # Saved in part: suggestions only for the loops still on their old rooms.
        suggested["loops"] = {n: a for n, a in suggested["loops"].items() if int(n) in empty}
        suggested["unmatched"] = [u for u in suggested["unmatched"] if set(u["loops"]) & empty]
    if not any(suggested["loops"].values()) and not suggested["unmatched"]:
        suggested = None
    connection.send_result(msg["id"], {
        "areas": areas,
        # A linked Room Thermostat older than 0.24 does not say which areas its rooms have.
        "rt_update": rt_too_old(hass, runtime.store),
        "suggested": suggested,
    })


@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/ask/chart",
                                  vol.Optional("hours"): vol.In([6, 24, 72]),
                                  vol.Optional("start"): _day_or_moment, vol.Optional("end"): _day_or_moment,
                                  vol.Optional("compare"): vol.Any(None, vol.In(["previous", "last_year", "custom", "none"])),
                                  vol.Optional("compare_start"): _iso, vol.Optional("compare_end"): _iso})
@websocket_api.async_response
async def ws_ask_chart(hass, connection, msg) -> None:
    """Supply, return and what the boiler was asked, over the last hours or the days picked."""
    runtime = _runtime(hass)
    cfg = runtime.store.config
    days: tuple = (None, None)
    if "hours" in msg:
        end = dt_util.now().replace(second=0, microsecond=0)
        start = end - timedelta(hours=msg["hours"])
    else:
        period = _asked_period(connection, msg, "Ask for hours, or a start and an end day")
        if period is None:
            return
        first, last, start, end, rolling = period
        if not rolling:
            days = (first, last)
    try:
        if msg.get("compare") == "custom":
            custom_window(msg, start, end, days[0] is None)
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    ids = {"sup": cfg.supply, "ret": cfg.ret, "ask": runtime.coordinator._ask_ids().get("asked")}
    points, step = await chart_for_period(hass, ids, start, end)
    compare = await _compared(hass, ids, msg.get("compare"), start, end, *days, msg)
    connection.send_result(msg["id"], {"start": start.timestamp(), "end": end.timestamp(), "step": step,
                                       "points": points, "compare": compare})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/settings/get"})
@callback
def ws_settings_get(hass, connection, msg) -> None:
    connection.send_result(msg["id"], _runtime(hass).store.config.to_dict())


def describe_change(old: Config, new: Config) -> str:
    """What the owner changed, in the words the page uses, for the loops it moves at once."""
    for before, after in ((old.area_settings, new.area_settings), (old.rooms, new.rooms)):
        for k, b in after.items():
            a = before.get(k)
            if a is None:
                continue
            if a.most_open != b.most_open:
                return f"you set Most loops open at once to {b.most_open}"
            if list(a.order) != list(b.order):
                return "you changed the loop order"
    return "you changed the settings"


async def _save_config(hass, cfg: Config) -> None:
    runtime = _runtime(hass)
    old = runtime.store.config
    runtime.store.config = cfg
    await runtime.store.async_save_now()
    runtime.coordinator.config_changed(describe_change(old, cfg))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/settings/save", vol.Required("config"): dict})
@websocket_api.async_response
async def ws_settings_save(hass, connection, msg) -> None:
    runtime = _runtime(hass)
    try:
        cfg = save_areas_or_rooms(hass, _validate(msg["config"]))
    except vol.Invalid as err:
        connection.send_error(msg["id"], *_refusal(err))
        return
    await _save_config(hass, cfg)
    connection.send_result(msg["id"], cfg.to_dict())


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/loop/set",
                                  vol.Required("n"): vol.All(int, vol.Range(1, 6)),
                                  vol.Required("mode"): vol.In(["auto", "open", "closed"])})
@websocket_api.async_response
async def ws_loop_set(hass, connection, msg) -> None:
    await _runtime(hass).coordinator.set_loop(msg["n"], msg["mode"])
    connection.send_result(msg["id"], {"n": msg["n"], "mode": msg["mode"]})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/loops/auto"})
@websocket_api.async_response
async def ws_all_auto(hass, connection, msg) -> None:
    await _runtime(hass).coordinator.set_all_auto()
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/isolate",
                                  vol.Required("n"): vol.All(int, vol.Range(1, 6))})
@websocket_api.async_response
async def ws_isolate(hass, connection, msg) -> None:
    await _runtime(hass).coordinator.isolate(msg["n"])
    connection.send_result(msg["id"], {"isolated": msg["n"]})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/open_all"})
@websocket_api.async_response
async def ws_open_all(hass, connection, msg) -> None:
    await _runtime(hass).coordinator.open_all()
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/restore"})
@websocket_api.async_response
async def ws_restore(hass, connection, msg) -> None:
    await _runtime(hass).coordinator.restore()
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/pump",
                                  vol.Required("on"): vol.Any(bool, None)})
@websocket_api.async_response
async def ws_pump(hass, connection, msg) -> None:
    await _runtime(hass).coordinator.hold_pump(msg["on"])
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/finished",
                                  vol.Required("step"): vol.All(int, vol.Range(1, 4)),
                                  vol.Optional("done", default=True): bool})
@websocket_api.async_response
async def ws_finished(hass, connection, msg) -> None:
    """Setup remembers finished steps, so it reopens at the next one and hides once all are done."""
    store = _runtime(hass).store
    steps = set(store.setup.get("finished") or [])
    if msg["done"]:
        steps.add(msg["step"])
    else:
        steps.discard(msg["step"])
    store.setup["finished"] = sorted(steps)
    store.setup.pop("step", None)
    await store.async_save_now()
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/finish"})
@websocket_api.async_response
async def ws_finish(hass, connection, msg) -> None:
    runtime = _runtime(hass)
    runtime.store.setup["done"] = True
    runtime.store.setup["finished"] = [1, 2, 3, 4]
    await runtime.coordinator.restore()
    await runtime.store.async_save_now()
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/measure_start"})
@websocket_api.async_response
async def ws_measure_start(hass, connection, msg) -> None:
    store = _runtime(hass).store
    store.setup["measure_start"] = dt_util.utcnow().timestamp()
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/measure_done"})
@websocket_api.async_response
async def ws_measure_done(hass, connection, msg) -> None:
    store = _runtime(hass).store
    began = store.setup.pop("measure_start", None)
    if began is None:
        connection.send_error(msg["id"], "not_started", "Press Measure first")
        return
    seconds = round(dt_util.utcnow().timestamp() - began)
    store.setup["actuator_measured"] = seconds
    cfg = store.config
    await _save_config(hass, replace(cfg, settings=replace(cfg.settings, actuator_s=seconds, pump_start_s=seconds)))
    connection.send_result(msg["id"], {"seconds": seconds})


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "room"


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/room_add",
                                  vol.Required("name"): str, vol.Optional("sensor"): vol.Any(None, str)})
@websocket_api.async_response
async def ws_room_add(hass, connection, msg) -> None:
    cfg = _runtime(hass).store.config
    rid = base = _slug(msg["name"])
    k = 2
    while rid in cfg.rooms:
        rid, k = f"{base}_{k}", k + 1
    room = Room(rid, msg["name"].strip(), "local", msg.get("sensor"), None, default_surface(msg["name"]), [], 1)
    await _save_config(hass, replace(cfg, rooms={**cfg.rooms, rid: room}))
    connection.send_result(msg["id"], asdict(room))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/map",
                                  vol.Required("n"): vol.All(int, vol.Range(1, 6)), vol.Required("rooms"): [str],
                                  vol.Optional("name"): str})
@websocket_api.async_response
async def ws_map(hass, connection, msg) -> None:
    runtime = _runtime(hass)
    cfg = runtime.store.config
    if area_mode(cfg):
        connection.send_error(msg["id"], "areas", "Loops heat areas now: choose them in Settings → Loops")
        return
    n = msg["n"]
    loops = {**cfg.loops, n: replace(cfg.loops[n], rooms=list(msg["rooms"]), name=msg.get("name") or cfg.loops[n].name)}
    try:
        cfg = normalize_rooms(replace(cfg, loops=loops), room_info(hass, cfg, "room_thermostat" in runtime.store.links))
    except vol.Invalid as err:
        connection.send_error(msg["id"], "unknown_room", str(err))
        return
    await _save_config(hass, cfg)
    connection.send_result(msg["id"], asdict(cfg.loops[n]))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/setup/calibrate",
                                  vol.Required("part"): vol.In(["one", "all"]),
                                  vol.Required("speed"): vol.All(int, vol.Range(0, 3)),
                                  vol.Required("lpm"): vol.All(vol.Coerce(float), vol.Range(0, 100)),
                                  vol.Optional("loop"): vol.All(int, vol.Range(1, 6))})
@websocket_api.async_response
async def ws_calibrate(hass, connection, msg) -> None:
    """One rotameter reading: one loop or all six open, at a pump speed (0 = pump off)."""
    cfg = _runtime(hass).store.config
    s = cfg.settings
    key = "flow_one" if msg["part"] == "one" else "flow_all"
    table = {**getattr(s, key), str(msg["speed"]): msg["lpm"]}
    settings = replace(s, **{key: table}, cal_loop=msg.get("loop", s.cal_loop))
    await _save_config(hass, replace(cfg, settings=settings))
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/exercise/run"})
@websocket_api.async_response
async def ws_exercise(hass, connection, msg) -> None:
    await _runtime(hass).coordinator.run_exercise()
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/pump/power_on"})
@websocket_api.async_response
async def ws_pump_power_on(hass, connection, msg) -> None:
    plug = _runtime(hass).store.config.settings.pump_plug
    if not plug:
        connection.send_error(msg["id"], "no_plug", "No pump plug is chosen")
        return
    select = f"select.{plug.split('.', 1)[1]}_power_on_behavior"
    await hass.services.async_call("select", "select_option", {"entity_id": select, "option": "on"}, blocking=True)
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/link", vol.Required("domain"): str})
@websocket_api.async_response
async def ws_link(hass, connection, msg) -> None:
    runtime, domain = _runtime(hass), msg["domain"]
    if domain not in MIN_VERSIONS:
        connection.send_error(msg["id"], "unknown_module", f"Underfloor heating does not link to {domain}")
        return
    if not hass.services.has_service(domain, "link"):
        connection.send_error(msg["id"], "not_installed",
                              f"{MODULE_NAMES.get(domain, domain)} is not installed, or too old to link")
        return
    if domain == "room_thermostat":
        from .services import relay_heaters

        rooms = relay_heaters(hass, [loop.relay for loop in runtime.store.config.loops.values()])
        if rooms:
            connection.send_error(msg["id"], "refused",
                                  f"Remove the underfloor relays from {', '.join(rooms)}'s heaters in Room Thermostat first")
            return
    try:
        answer = await hass.services.async_call(
            domain, "link", {"domain": DOMAIN, "entry_id": runtime.entry.entry_id, "version": await own_version(hass)},
            blocking=True, return_response=True)
    except Exception as err:  # noqa: BLE001 - the other module's own words
        connection.send_error(msg["id"], "refused", str(err))
        return
    runtime.store.links[domain] = Link(answer["entry_id"], answer["version"])
    await runtime.store.async_save_now()
    await runtime.coordinator.evaluate("linked")
    connection.send_result(msg["id"], {"linked": domain})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/unlink", vol.Required("domain"): str})
@websocket_api.async_response
async def ws_unlink(hass, connection, msg) -> None:
    runtime, domain = _runtime(hass), msg["domain"]
    if hass.services.has_service(domain, "unlink"):
        try:
            await hass.services.async_call(domain, "unlink", {"domain": DOMAIN}, blocking=True, return_response=True)
        except Exception as err:  # noqa: BLE001 - its own words, shown in the row
            # Forgetting the link here while the other module keeps it would leave the two
            # disagreeing; the link stays until the other module has let go.
            connection.send_error(msg["id"], "refused", f"{MODULE_NAMES.get(domain, domain)} did not unlink: {err}")
            return
    await unlink(runtime, domain)
    connection.send_result(msg["id"], {"unlinked": domain})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "underfloor_heating/links"})
@websocket_api.async_response
async def ws_links(hass, connection, msg) -> None:
    """The Linked modules section: each other module's state, versions and what came from it. Never a key."""
    from .const import FLOW_FROM, NEWER, STALE_DEMAND_S
    from .linked_modules import peer

    runtime = _runtime(hass)
    c, store = runtime.coordinator, runtime.store
    now = c._now()
    modules = []
    for domain in ("room_thermostat", "ebus_boiler"):
        row = await peer(hass, domain, domain in store.links, link_min=MIN_VERSIONS[domain], flow_min=FLOW_FROM[domain],
                         newer=NEWER.get(domain))
        if domain == "room_thermostat":
            told = [d for room, d in c.demands.items() if not room.startswith("area:")]
            row["facts"] = {"at": max((d.at for d in told), default=None),
                            "count": sum(1 for d in told if d.demand and now - d.at < STALE_DEMAND_S)}
        else:
            row["facts"] = {"at": c.boiler_ok_at, "flow": c.request_flow if c.request_at is not None else None}
        modules.append(row)
    connection.send_result(msg["id"], {"self": DOMAIN, "version": await own_version(hass), "modules": modules})


@callback
def async_register(hass: HomeAssistant) -> None:
    for command in (ws_areas, ws_subscribe, ws_history, ws_chart, ws_ask_chart, ws_settings_get, ws_settings_save, ws_loop_set, ws_all_auto,
                    ws_isolate, ws_open_all, ws_restore, ws_pump, ws_finished, ws_finish, ws_measure_start, ws_measure_done, ws_room_add,
                    ws_map, ws_calibrate, ws_exercise, ws_pump_power_on, ws_link, ws_unlink, ws_links):
        websocket_api.async_register_command(hass, command)
