"""Everything the module remembers across restarts.

Loop states keep their last change time, so the minimum open and closed times
survive a restart. Configuration changes are saved at once; history is saved
with a short delay.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DAYS_KEEP, LOG_DAYS, STORE_KEY, STORE_VERSION
from .decide import Demand, Guard, LoopState
from .model import Config, default_config
from .rooms import RoomState
from .stats import DayStats

SAVE_DELAY = 10


@dataclass(frozen=True)
class Link:
    entry_id: str
    version: str


@dataclass(frozen=True)
class Entry:
    t: float
    what: str
    why: str
    source: str = "Underfloor"
    loop: int | None = None  # a valve change: which loop, and whether it opened
    open: bool | None = None


def _known(cls: type, data: dict[str, Any] | None) -> dict[str, Any]:
    names = {f.name for f in fields(cls)}
    return {k: v for k, v in (data or {}).items() if k in names}


class UfhStore:
    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.config: Config = default_config()
        self.loops: dict[int, LoopState] = {}
        self.rooms: dict[str, RoomState] = {}
        self.heard: set[str] = set()
        self.demands: dict[str, Demand] = {}  # the last demand per room, so a restart forgets nothing
        self.guard = Guard("ok", None)
        self.links: dict[str, Link] = {}
        self.days: dict[str, DayStats] = {}
        self.log: list[Entry] = []
        self.setup: dict[str, Any] = {}
        self.last_opened: dict[int, float] = {}
        self.exercise_last: float | None = None
        self.ask: dict[str, Any] = {}  # since, levels, decision, computed_at: how warm the floor asks
        # Room Thermostat's rooms as last seen ({id: {name, areas, floor}}), for while its entities are missing
        self.rt_areas: dict[str, dict[str, Any]] = {}
        self.sensor_seen: dict[str, float] = {}  # area decider → when its own sensor last gave a reading

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.config = Config.from_dict(data["config"]) if data.get("config") else default_config()
        self.loops = {int(k): LoopState(**_known(LoopState, v)) for k, v in (data.get("loops") or {}).items()}
        self.rooms = {k: RoomState(**_known(RoomState, v)) for k, v in (data.get("rooms") or {}).items()}
        self.heard = set(data.get("heard") or [])
        self.demands.clear()
        self.demands.update({k: Demand(**_known(Demand, v)) for k, v in (data.get("demands") or {}).items()})
        self.guard = Guard(**_known(Guard, data.get("guard"))) if data.get("guard") else Guard("ok", None)
        self.links = {d: Link(**_known(Link, v)) for d, v in (data.get("links") or {}).items()}
        self.days = {}
        for k, v in (data.get("days") or {}).items():
            day = _known(DayStats, v)
            day["open_min"] = {int(n): m for n, m in (day.get("open_min") or {}).items()}
            self.days[k] = DayStats(**day)
        self.log = [Entry(**_known(Entry, e)) for e in data.get("log") or []]
        self.setup = dict(data.get("setup") or {})
        self.last_opened = {int(k): v for k, v in (data.get("last_opened") or {}).items()}
        self.exercise_last = data.get("exercise_last")
        self.ask = dict(data.get("ask") or {})
        self.rt_areas = {k: dict(v) for k, v in (data.get("rt_areas") or {}).items() if isinstance(v, dict)}
        self.sensor_seen = {k: float(v) for k, v in (data.get("sensor_seen") or {}).items()}

    def _data(self) -> dict[str, Any]:
        return {
            "config": self.config.to_dict(),
            "loops": {str(n): asdict(s) for n, s in self.loops.items()},
            "rooms": {k: asdict(v) for k, v in self.rooms.items()},
            "heard": sorted(self.heard),
            "demands": {k: asdict(v) for k, v in self.demands.items()},
            "guard": asdict(self.guard),
            "links": {d: asdict(link) for d, link in self.links.items()},
            "days": {k: {**asdict(v), "open_min": {str(n): m for n, m in v.open_min.items()}}
                     for k, v in sorted(self.days.items())},
            "log": [asdict(e) for e in self.log],
            "setup": self.setup,
            "last_opened": {str(n): t for n, t in self.last_opened.items()},
            "exercise_last": self.exercise_last,
            "ask": self.ask,
            "rt_areas": self.rt_areas,
            "sensor_seen": self.sensor_seen,
        }

    async def async_save_now(self) -> None:
        await self._store.async_save(self._data())

    def schedule_save(self) -> None:
        self._store.async_delay_save(self._data, SAVE_DELAY)

    def add_log(self, entry: Entry, now: float) -> None:
        self.log.append(entry)
        cutoff = now - LOG_DAYS * 86400
        self.log = [e for e in self.log if e.t >= cutoff]

    def put_day(self, day: DayStats) -> None:
        self.days[day.date] = day
        keep = sorted(self.days)[-DAYS_KEEP:]
        self.days = {k: self.days[k] for k in keep}
