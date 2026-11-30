"""Rooms from Home Assistant areas: who decides each area a loop heats.

A loop heats areas. An area in a Room Thermostat room is decided by that room
(its set_room_demand, `room` = the room id). Any other area by its rule:
- "sensor": a room known only here, with that temperature sensor;
- "follow": whatever decides the followed area;
- "keep_warm": open all heating season, within the surface and safety limits.

From these, `build` makes the same Room objects the room logic (rooms.py) and
the decision (decide.py) have always run on, so both stay unchanged. Until the
owner saves areas (no loop has any), `build` returns the configuration as it is.

Pure: no Home Assistant.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any

from .const import SURFACE_MAX
from .model import AreaFloor, Config, Room, Shared, area_mode, default_surface

PREFIX = "area:"
TARGET = 21.0  # an area on its own sensor: the target until the owner sets one
TARGET_MIN, TARGET_MAX = 10.0, 30.0
HYST = 0.3  # demand below target − this, released at target + this
FROST_AT, FROST_RECOVERY = 5.0, 1.0  # as Room Thermostat  # decider id of an area decided here, never a Room Thermostat room id
MODES = ("sensor", "follow", "keep_warm")


@dataclass(frozen=True)
class RtRoom:
    id: str
    name: str
    areas: tuple[str, ...] = ()
    floor: bool = True  # the room heats with the floor; only then does it decide its areas here
    live: bool = True  # its entity has a state now (not only remembered)


@dataclass(frozen=True)
class Decider:
    kind: str  # "rt" | "sensor" | "follow" | "keep_warm" | "none"
    id: str | None  # the room id the loop maps to; None: nothing decides the area
    base: str  # what finally decides: kind, or for "follow" the followed area's
    room_id: str | None = None
    name: str | None = None
    sensor: str | None = None
    follow_area: str | None = None
    source: str | None = None  # "follow": the decider whose demand it mirrors

    def payload(self) -> dict[str, Any]:
        out: dict[str, Any] = {"kind": self.kind}
        for key in ("room_id", "name", "sensor", "follow_area"):
            value = getattr(self, key)
            if value is not None:
                out[key] = value
        if self.kind == "follow":
            out["follows"] = self.base
        return out


@dataclass(frozen=True)
class Built:
    config: Config  # loops' rooms are decider ids; rooms are the deciders
    keep_warm: frozenset[str] = frozenset()
    targets: dict[str, float] = field(default_factory=dict)  # decider id → target, for areas on their own sensor
    areas: dict[int, list[tuple[str, Decider]]] = field(default_factory=dict)
    follows: dict[str, str] = field(default_factory=dict)  # follower decider id → the decider it mirrors
    floors: dict[str, AreaFloor] = field(default_factory=dict)  # area → its floor settings (stored, or the old room's)
    covers: dict[str, list[str]] = field(default_factory=dict)  # decider id → the areas it decides
    surfaces: dict[int, list[tuple[str, str, float]]] = field(default_factory=dict)  # loop → (name, floor sensor, limit)
    windows: dict[str, list[str]] = field(default_factory=dict)  # decider id → its window sensors


def rt_owner(area: str, rt_rooms: list[RtRoom]) -> RtRoom | None:
    """The Room Thermostat room that decides an area: one that has it and heats with the floor; a room
    with a state now before one only remembered."""
    rooms = [r for r in rt_rooms if area in r.areas and r.floor]
    return next((r for r in rooms if r.live), rooms[0] if rooms else None)


def decider(area: str, rules: dict[str, dict], rt_rooms: list[RtRoom], names: dict[str, str],
            _seen: tuple[str, ...] = ()) -> Decider:
    room = rt_owner(area, rt_rooms)
    if room is not None:
        return Decider("rt", room.id, "rt", room_id=room.id, name=room.name)
    rule = rules.get(area) or {}
    mode = rule.get("mode")
    label = names.get(area, area)
    if mode == "sensor" and rule.get("sensor"):
        return Decider("sensor", PREFIX + area, "sensor", name=label, sensor=rule["sensor"])
    if mode == "keep_warm":
        return Decider("keep_warm", PREFIX + area, "keep_warm", name=label)
    target = rule.get("follow_area")
    if mode == "follow" and target and target != area and target not in _seen:
        t = decider(target, rules, rt_rooms, names, _seen + (area,))
        if t.id is None:
            return Decider("follow", None, "none", name=names.get(target, target), follow_area=target)
        return Decider("follow", PREFIX + area, t.base, room_id=t.room_id, name=names.get(target, target),
                       sensor=t.sensor, follow_area=target, source=t.source if t.kind == "follow" else t.id)
    return Decider("none", None, "none", name=label)


def _legacy_rooms(cfg: Config, rt_rooms: list[RtRoom], names: dict[str, str]) -> dict[str, Room]:
    """Decider id → the old room it replaces: the same Room Thermostat room, or the old local room
    whose name or sensor's area is the area."""
    out = {rid: room for rid, room in cfg.rooms.items()}
    by_id = {r.id: r for r in rt_rooms}
    by_name = _by_name(names)
    for rid, room in cfg.rooms.items():
        if rid in by_id:
            continue
        for a in _areas_for(rid, room, by_id, by_name, {}):
            out.setdefault(PREFIX + a, room)
    return out


def build(cfg: Config, rt_rooms: list[RtRoom], names: dict[str, str]) -> Built:
    """The configuration the room logic runs on. Before areas are saved: the configuration itself."""
    if not area_mode(cfg):
        return Built(cfg)
    per_loop: dict[int, list[tuple[str, Decider]]] = {}
    loops = {}
    first: dict[str, Decider] = {}
    covers: dict[str, list[str]] = {}
    legacy_ids: dict[str, list[int]] = {}
    for n, loop in sorted(cfg.loops.items()):
        if not loop.areas:
            # A loop not given areas yet keeps its old rooms, as before areas.
            ids = [r for r in loop.rooms if r in cfg.rooms]
            for r in ids:
                legacy_ids.setdefault(r, []).append(n)
            per_loop[n] = []
            loops[n] = replace(loop, rooms=ids)
            continue
        decs = [(a, decider(a, cfg.area_rules, rt_rooms, names)) for a in dict.fromkeys(loop.areas)]
        per_loop[n] = decs
        for a, d in decs:
            if d.id:
                first.setdefault(d.id, d)
                if a not in covers.setdefault(d.id, []):
                    covers[d.id].append(a)
        loops[n] = replace(loop, rooms=list(dict.fromkeys(d.id for _a, d in decs if d.id)))
    old = _legacy_rooms(cfg, rt_rooms, names)
    floors: dict[str, AreaFloor] = {}
    for n in sorted(loops):
        for a, d in per_loop[n]:
            if a in floors:
                continue
            stored = cfg.area_settings.get(a)
            legacy = old.get(d.id) if d.id else old.get(PREFIX + a)
            if stored is not None:
                floors[a] = stored
            elif legacy is not None:
                floors[a] = AreaFloor(legacy.floor_sensor, legacy.surface_max, legacy.window_sensor,
                                      list(legacy.order), legacy.most_open)
            else:
                floors[a] = AreaFloor(surface_max=default_surface(names.get(a, a)))
    rooms: dict[str, Room] = {}
    keep: set[str] = set()
    targets: dict[str, float] = {}
    follows: dict[str, str] = {}
    for rid, d in first.items():
        if d.kind == "rt":
            name = d.name or rid
        else:
            area = rid[len(PREFIX):]
            name = names.get(area, area)
        mine = [m for m in sorted(loops) if rid in loops[m].rooms]
        src = next((floors[a] for a in covers[rid] if floors[a].order), None)
        if src is None and rid in old and old[rid].order:
            src = AreaFloor(order=list(old[rid].order), most_open=old[rid].most_open)
        prev = list(src.order) if src else []
        order = [m for m in prev if m in mine] + [m for m in mine if m not in prev]
        most = src.most_open if src else 1
        if d.base == "keep_warm":
            keep.add(rid)
        if d.kind in ("keep_warm", "follow"):
            most = len(order)  # every loop of a kept-warm or following area opens together
        if d.kind == "follow":
            follows[rid] = d.source
        sensor = None
        if d.kind == "sensor":
            sensor = d.sensor
            targets[rid] = target_of(cfg.area_rules.get(rid[len(PREFIX):]) or {})
        rooms[rid] = Room(rid, name, "rt" if d.kind == "rt" else "local", sensor, None, SURFACE_MAX,
                          order, min(max(most, 1), max(len(order), 1)), None)
    for rid in legacy_ids:
        if rid in rooms:
            continue
        r = cfg.rooms[rid]
        mine = [m for m in sorted(loops) if rid in loops[m].rooms]
        order = [m for m in r.order if m in mine] + [m for m in mine if m not in r.order]
        rooms[rid] = replace(r, order=order, most_open=min(max(r.most_open, 1), max(len(order), 1)))
    surfaces: dict[int, list[tuple[str, str, float]]] = {}
    for n, loop in loops.items():
        if cfg.loops[n].areas:
            surfaces[n] = [(names.get(a, a), floors[a].floor_sensor, floors[a].surface_max)
                           for a, _d in per_loop[n] if floors[a].floor_sensor]
        else:
            surfaces[n] = [(cfg.rooms[r].name, cfg.rooms[r].floor_sensor, cfg.rooms[r].surface_max)
                           for r in loop.rooms if cfg.rooms[r].floor_sensor]
    windows: dict[str, list[str]] = {}
    for rid, covered in covers.items():
        windows[rid] = [floors[a].window_sensor for a in covered if floors[a].window_sensor]
    for rid in legacy_ids:
        if cfg.rooms[rid].window_sensor and cfg.rooms[rid].window_sensor not in windows.get(rid, []):
            windows.setdefault(rid, []).append(cfg.rooms[rid].window_sensor)
    shared = {n: cfg.shared.get(n) or Shared(n) for n, loop in loops.items() if len(loop.rooms) >= 2}
    return Built(replace(cfg, loops=loops, rooms=rooms, shared=shared), frozenset(keep), targets=targets,
                 areas=per_loop, follows=follows, floors=floors, covers=covers, surfaces=surfaces, windows=windows)


def target_of(rule: dict) -> float:
    t = rule.get("target")
    return float(t) if isinstance(t, (int, float)) and not isinstance(t, bool) else TARGET


def sensor_demand(was_on: bool, was_frost: bool, temperature: float | None, target: float
                  ) -> tuple[bool, bool] | None:
    """(demand, frost) for an area on its own sensor, like a room: demand below target − 0.3,
    released at target + 0.3, kept in between. No reading: nothing."""
    if temperature is None:
        return None
    if temperature < target - HYST:
        on = True
    elif temperature >= target + HYST:
        on = False
    else:
        on = was_on
    frost = temperature < FROST_AT or (was_frost and temperature < FROST_AT + FROST_RECOVERY)
    return on or frost, frost


# ---- saving ---------------------------------------------------------------------------


class AreaInvalid(ValueError):
    """A refusal that names its field (sent as invalid:<path>)."""

    def __init__(self, message: str, *path) -> None:
        super().__init__(message)
        self.message = message
        self.path = [str(p) for p in path]


def _is_entity(value) -> bool:
    return isinstance(value, str) and "." in value and not value.startswith(".") and not value.endswith(".")


def check(cfg: Config, known: dict[str, str], rt_rooms: list[RtRoom]) -> Config:
    """Refuse unknown areas and broken rules; keep only the rules that can matter. A rule for an
    area a Room Thermostat room decides is kept: it is what decides once the room no longer does."""
    used: list[str] = []
    for n, loop in sorted(cfg.loops.items()):
        for a in loop.areas:
            if a not in known:
                raise AreaInvalid(f"{loop.name} heats an area that is not in Home Assistant ({a})", "loops", n, "areas")
        if len(set(loop.areas)) != len(loop.areas):
            cfg = replace(cfg, loops={**cfg.loops, n: replace(loop, areas=list(dict.fromkeys(loop.areas)))})
        used += [a for a in loop.areas if a not in used]
    rules: dict[str, dict] = {}
    todo = list(used)
    while todo:
        area = todo.pop(0)
        if area in rules:
            continue
        rule = cfg.area_rules.get(area)
        if not rule:
            continue
        name = known.get(area, area)
        mode = rule.get("mode")
        if mode not in MODES:
            raise AreaInvalid(f"Choose how {name} is decided", "area_rules", area, "mode")
        if mode == "sensor":
            if not _is_entity(rule.get("sensor")):
                raise AreaInvalid(f"Choose the sensor that decides {name}", "area_rules", area, "sensor")
            target = rule.get("target", TARGET)
            if (isinstance(target, bool) or not isinstance(target, (int, float))
                    or not TARGET_MIN <= target <= TARGET_MAX):
                raise AreaInvalid(f"{name}'s target must be {TARGET_MIN:g}–{TARGET_MAX:g} °C", "area_rules", area, "target")
            rules[area] = {"mode": mode, "sensor": rule["sensor"], "target": float(target)}
        elif mode == "follow":
            target = rule.get("follow_area")
            if not target or target not in known or target == area:
                raise AreaInvalid(f"Choose the area {name} follows", "area_rules", area, "follow_area")
            rules[area] = {"mode": mode, "follow_area": target}
            todo.append(target)
        else:
            rules[area] = {"mode": mode}
    for area in rules:
        seen, at = [area], area
        while (rules.get(at) or {}).get("mode") == "follow":
            nxt = rules[at]["follow_area"]
            if nxt in seen:
                circle = " → ".join(known.get(a, a) for a in seen + [nxt])
                raise AreaInvalid(f"Areas follow each other in a circle: {circle}", "area_rules", area, "follow_area")
            seen.append(nxt)
            at = nxt
    return replace(cfg, area_rules=rules)


def settle(cfg: Config, rt_rooms: list[RtRoom], names: dict[str, str]) -> Config:
    """Store every heated area's floor settings, by area. An area without stored settings starts
    from the old room it replaces, so floor sensors, limits, window sensors and loop order carry over;
    each area keeps its decider's loop order."""
    if not area_mode(cfg):
        return cfg
    built = build(cfg, rt_rooms, names)
    out = dict(cfg.area_settings)
    for a, f in built.floors.items():
        rid = next((r for r, areas in built.covers.items() if a in areas), None)
        room = built.config.rooms.get(rid) if rid else None
        out[a] = replace(f, order=list(room.order), most_open=room.most_open) if room else f
    return replace(cfg, area_settings=out)


def lost_floor_sensors(cfg: Config, built: Built) -> list[str]:
    """Old rooms' floor sensors no area uses any more: a surface limit that would be dropped."""
    if not area_mode(cfg):
        return []
    used = {f.floor_sensor for f in built.floors.values() if f.floor_sensor}
    used |= {sensor for floors in built.surfaces.values() for _name, sensor, _limit in floors}  # loops on old rooms
    return sorted({r.floor_sensor for r in cfg.rooms.values() if r.floor_sensor and r.floor_sensor not in used})


# ---- suggestions for an existing setup -----------------------------------------------------


def _norm(name: str) -> str:
    name = re.sub(r"\bthermostat\b", " ", name, flags=re.IGNORECASE)
    return " ".join(re.sub(r"[^\w]+", " ", name.lower()).split())


def _by_name(names: dict[str, str]) -> dict[str, str]:
    return {_norm(n): a for a, n in names.items() if _norm(n)}


def _match(part: str, by_name: dict[str, str]) -> str | None:
    """An area named exactly so, or the only one whose name starts with it ("Utility" → "Utility Room")."""
    if not part:
        return None
    if part in by_name:
        return by_name[part]
    near = [a for n, a in by_name.items() if n.startswith(part + " ")]
    return near[0] if len(near) == 1 else None


def _areas_for(rid: str, room: Room | None, rt_by_id: dict[str, RtRoom], by_name: dict[str, str],
               sensor_area: dict[str, str]) -> list[str]:
    rt = rt_by_id.get(rid)
    if rt is not None and rt.areas:
        return list(rt.areas)
    name = rt.name if rt is not None else room.name if room is not None else rid
    whole = by_name.get(_norm(name))
    if whole:
        return [whole]
    parts = [_match(_norm(p), by_name) for p in re.split(r"\s*(?:/|&|,|\+|\band\b)\s*", name, flags=re.IGNORECASE)]
    found = [p for p in parts if p]
    if found:
        return list(dict.fromkeys(found))
    sensor = room.sensor if room is not None else None
    if sensor and sensor_area.get(sensor):
        return [sensor_area[sensor]]
    return []


def suggest(cfg: Config, rt_rooms: list[RtRoom], names: dict[str, str], sensor_area: dict[str, str]) -> dict[str, Any]:
    """Areas for each loop from its old rooms: Room Thermostat rooms' areas, then names
    (ignoring "Thermostat"), then the area of the room's sensor. Rooms with none are listed."""
    rt_by_id = {r.id: r for r in rt_rooms}
    by_name = _by_name(names)
    found: dict[str, list[str]] = {}
    ids = list(dict.fromkeys([r for loop in cfg.loops.values() for r in loop.rooms] + list(cfg.rooms)))
    for rid in ids:
        found[rid] = _areas_for(rid, cfg.rooms.get(rid), rt_by_id, by_name, sensor_area)
    loops = {str(n): list(dict.fromkeys(a for r in loop.rooms for a in found.get(r, [])))
             for n, loop in sorted(cfg.loops.items())}
    rules: dict[str, dict] = {}
    for rid, areas in found.items():
        room = cfg.rooms.get(rid)
        if rid in rt_by_id or room is None or not room.sensor:
            continue
        for a in areas:
            if rt_owner(a, rt_rooms) is None and a not in rules and (len(areas) == 1 or sensor_area.get(room.sensor) == a):
                rules[a] = {"mode": "sensor", "sensor": room.sensor, "target": TARGET}
    # Every suggested area with a temperature sensor gets a rule on it; for an area a Room Thermostat room
    # decides, that is what decides once the area leaves the room. Keep warm is only ever the owner's pick.
    in_area: dict[str, list[str]] = {}
    for entity, area in sorted(sensor_area.items()):
        in_area.setdefault(area, []).append(entity)
    for a in dict.fromkeys(x for areas in loops.values() for x in areas):
        if a in rules:
            continue
        if in_area.get(a):
            rules[a] = {"mode": "sensor", "sensor": in_area[a][0], "target": TARGET}

    def label(rid: str) -> str:
        rt = rt_by_id.get(rid)
        return rt.name if rt else cfg.rooms[rid].name if rid in cfg.rooms else rid
    was = {str(n): [label(r) for r in loop.rooms] for n, loop in sorted(cfg.loops.items())}
    unmatched = [{"id": rid, "name": label(rid), "loops": [n for n, loop in sorted(cfg.loops.items()) if rid in loop.rooms]}
                 for rid, areas in found.items() if not areas]
    return {"loops": loops, "rules": rules, "was": was, "unmatched": unmatched}
