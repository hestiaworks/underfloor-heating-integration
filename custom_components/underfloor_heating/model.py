"""What the manifold is: loops, the rooms they heat, and the settings.

Pure: no Home Assistant. Stored as plain JSON through `to_dict`/`from_dict`,
which ignore unknown keys and fill missing ones, so older stores keep loading.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any, Literal

from .const import (
    ACTUATOR_S,
    ADD_AFTER_S,
    ADD_BELOW,
    DEFAULT_RELAYS,
    DEFAULT_RETURN,
    DEFAULT_SUPPLY,
    DEFAULT_VALVE_TYPE,
    EXERCISE,
    ASK_MIN_OVER,
    ASK_START_OVER,
    ASK_WANT_UNDER,
    FLOOR_MARGIN,
    GUARD_CUT_MARGIN,
    GUARD_WARN_MARGIN,
    LOOPS,
    MIN_CLOSED_S,
    MIN_OPEN_S,
    MIXING,
    PUMP_SPEED,
    PUMP_START_S,
    PUMP_STOP_S,
    SHARED_MARGIN,
    SURFACE_MAX,
    SURFACE_MAX_BATHROOM,
    WINDOW_DELAY_S,
)


@dataclass(frozen=True)
class Loop:
    n: int
    name: str
    relay: str
    valve_type: Literal["no", "nc"] = DEFAULT_VALVE_TYPE
    rooms: list[str] = field(default_factory=list)  # before areas: room ids; kept unused once areas are saved
    areas: list[str] = field(default_factory=list)  # Home Assistant area ids the loop heats
    always_open: bool = False  # open all heating season; only a room clearly over target closes it


@dataclass(frozen=True)
class Room:
    id: str
    name: str
    source: Literal["rt", "local"]  # Room Thermostat's room, or one known only here
    sensor: str | None = None  # room temperature, for rooms known only here
    floor_sensor: str | None = None
    surface_max: float = SURFACE_MAX
    order: list[int] = field(default_factory=list)  # the room's loops, in opening order
    most_open: int = 1
    window_sensor: str | None = None  # pauses the room's loops while open (also Room Thermostat's window state)


@dataclass(frozen=True)
class AreaFloor:
    """An area's floor settings, kept by area so they survive a change of who decides it."""
    floor_sensor: str | None = None
    surface_max: float = SURFACE_MAX
    window_sensor: str | None = None
    order: list[int] = field(default_factory=list)  # its decider's loops in opening order
    most_open: int = 1


@dataclass(frozen=True)
class Shared:
    n: int
    roles: Literal["automatic", "chosen"] = "automatic"
    opener: str | None = None
    closer: str | None = None
    margin: float = SHARED_MARGIN


@dataclass(frozen=True)
class Settings:
    min_open_s: float = MIN_OPEN_S
    min_closed_s: float = MIN_CLOSED_S
    actuator_s: float = ACTUATOR_S
    pump_plug: str | None = None
    pump_start_s: float = PUMP_START_S
    pump_stop_s: float = PUMP_STOP_S
    pump_speed: int = PUMP_SPEED
    # Rotameter readings through one loop, l/min, by pump speed ("0" = pump off, "1"–"3"):
    flow_one: dict = field(default_factory=dict)  # only that loop open
    flow_all: dict = field(default_factory=dict)  # all six open
    cal_loop: int = 1  # the rotameter read during calibration
    mixing: float = MIXING
    floor_margin: float = FLOOR_MARGIN  # the starting point: mixing + this, until there is data
    # How warm the floor asks the boiler to be (see asking.py):
    ask_mode: str = "adaptive"  # "adaptive": keeps the floor water at ask_want; "fixed": ask_fixed
    ask_fixed: float | None = None  # None = mixing + floor_margin
    ask_want: float = MIXING - ASK_WANT_UNDER  # the floor water wanted
    ask_close: float = 0.5
    ask_start: float = MIXING + ASK_START_OVER
    ask_min: float = MIXING + ASK_MIN_OVER
    ask_max: float = 55
    ask_step: float = 2
    ask_check_s: float = 1200
    ask_down_checks: int = 2  # checks above the band in a row before one step down
    guard_warn: float = MIXING + GUARD_WARN_MARGIN
    guard_cut: float = MIXING + GUARD_CUT_MARGIN
    add_below: float = ADD_BELOW
    add_after_s: float = ADD_AFTER_S
    rotate: bool = False
    always_margin: float = 0.5  # an always-open loop closes when its room is this far over target
    window_pause: bool = True  # pause floor loops while a window is open
    window_delay_s: float = WINDOW_DELAY_S
    surface_limit: bool = False  # needs a floor sensor; off by default
    season: bool = True  # used only while Room Thermostat is not linked
    exercise: dict = field(default_factory=lambda: dict(EXERCISE))


@dataclass(frozen=True)
class Config:
    loops: dict[int, Loop]
    rooms: dict[str, Room] = field(default_factory=dict)
    shared: dict[int, Shared] = field(default_factory=dict)
    settings: Settings = field(default_factory=Settings)
    supply: str = DEFAULT_SUPPLY
    ret: str = DEFAULT_RETURN
    # Per area without a Room Thermostat room: {"mode": "sensor"|"follow"|"keep_warm", "sensor"?, "follow_area"?}
    area_rules: dict[str, dict] = field(default_factory=dict)
    # Once areas are saved: each area's floor settings (floor and window sensors, limit, loop order).
    area_settings: dict[str, AreaFloor] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "loops": {str(n): asdict(loop) for n, loop in self.loops.items()},
            "rooms": {k: asdict(r) for k, r in self.rooms.items()},
            "shared": {str(n): asdict(s) for n, s in self.shared.items()},
            "settings": asdict(self.settings),
            "supply": self.supply,
            "ret": self.ret,
            "area_rules": {a: dict(r) for a, r in self.area_rules.items()},
            "area_settings": {k: asdict(r) for k, r in self.area_settings.items()},
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Config:
        base = default_config()
        loops = dict(base.loops)
        for key, raw in (d.get("loops") or {}).items():
            n = int(key)
            loops[n] = _build(Loop, {"n": n, "name": f"Loop {n}", "relay": DEFAULT_RELAYS.get(n, ""), **raw})
        rooms = {k: _build(Room, {"id": k, "name": k, "source": "local", **raw}) for k, raw in (d.get("rooms") or {}).items()}
        shared = {int(k): _build(Shared, {"n": int(k), **raw}) for k, raw in (d.get("shared") or {}).items()}
        area_settings = {str(k): _build(AreaFloor, raw) for k, raw in (d.get("area_settings") or {}).items()
                         if isinstance(raw, dict)}
        rules = {str(a): dict(r) for a, r in (d.get("area_rules") or {}).items() if isinstance(r, dict)}
        return cls(
            loops=loops, rooms=rooms, shared=shared, area_rules=rules, area_settings=area_settings,
            settings=_settings(d.get("settings") or {}),
            supply=d.get("supply", base.supply), ret=d.get("ret", base.ret),
        )


def _settings(raw: dict[str, Any]) -> Settings:
    """Older stores: "auto" (worked out from history) became Adaptive; the new numbers are
    counted from the house's own mixing valve, not the defaults'."""
    raw = dict(raw)
    if raw.get("ask_mode") == "auto":
        raw["ask_mode"] = "adaptive"
    mixing = raw.get("mixing", MIXING)
    if isinstance(mixing, (int, float)) and not isinstance(mixing, bool):
        raw.setdefault("ask_want", mixing - ASK_WANT_UNDER)
        raw.setdefault("ask_start", mixing + ASK_START_OVER)
        raw.setdefault("ask_min", mixing + ASK_MIN_OVER)
    return _build(Settings, raw)


def _build(kind, raw: dict[str, Any]):
    known = {f.name for f in fields(kind)}
    return kind(**{k: v for k, v in raw.items() if k in known})


def default_config() -> Config:
    return Config(loops={n: Loop(n, f"Loop {n}", DEFAULT_RELAYS[n]) for n in LOOPS})


def default_surface(room_name: str) -> float:
    return SURFACE_MAX_BATHROOM if "bath" in room_name.lower() else SURFACE_MAX


def speed_key(s: Settings, pump_on: bool | None) -> str:
    """Which readings apply: pump off while its plug is off, else the speed set on the pump."""
    return "0" if pump_on is False else str(s.pump_speed)


def calibrated(s: Settings) -> bool:
    return s.flow_one.get(str(s.pump_speed)) is not None


def area_mode(cfg: Config) -> bool:
    """Areas decide once the owner has saved any; until then the old rooms do, exactly as before."""
    return any(loop.areas for loop in cfg.loops.values())


def shared_loops(cfg: Config) -> set[int]:
    return {n for n, loop in cfg.loops.items() if len(loop.rooms) >= 2}


def floor_minimum(s: Settings) -> float:
    """The starting point: what the floor asks before there is data, and the fixed value's default."""
    return s.mixing + s.floor_margin


def fixed_ask(s: Settings) -> float:
    return s.ask_fixed if s.ask_fixed is not None else floor_minimum(s)


def guard_defaults(mixing: float) -> tuple[float, float]:
    return mixing + GUARD_WARN_MARGIN, mixing + GUARD_CUT_MARGIN
