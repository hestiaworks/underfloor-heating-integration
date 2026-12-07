"""Room logic: which loops a room's demand opens.

- A room with one loop: demand opens it, no demand closes it.
- A room with several loops: the first `most_open` in its order open; the next is
  added after the room stays `add_below` °C behind for `add_after_s`; extras
  close first, one at a time, once it is back within `add_below`.
- A loop always open in the heating season: open, unless its (warmest) room is more than
  `always_margin` over target; then closed until that room is back at target. It takes no
  place in its room's order, so the room's other loops share "most loops open at once".
- A loop shared by several rooms: the opening room opens it while below target,
  the closing room closes it at target, any room over its target by the margin
  closes it early. A kept-warm member keeps it open; only the margin closes it then.

Pure. Demands older than STALE_DEMAND_S count as no demand.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from .const import STALE_DEMAND_S
from .decide import Demand
from .model import Config, Room, Shared


@dataclass(frozen=True)
class RoomState:
    added: int = 0
    behind_since: float | None = None
    lead_shift: int = 0
    shift_day: str | None = None


def fresh(d: Demand | None, now: float) -> Demand | None:
    if d is None or now - d.at > STALE_DEMAND_S:
        return None
    return d


def _stale_why(d: Demand | None, now: float) -> str:
    if d is None:
        return "No demand from Room Thermostat"
    return f"Not heard from Room Thermostat for {int((now - d.at) // 60)} min: counted as no demand"


def _behind(d: Demand) -> float | None:
    if d.temperature is None or d.target is None:
        return None
    return d.target - d.temperature


def _multi(cfg: Config, room: Room, d: Demand | None, st: RoomState, now: float, today: str,
           raw: Demand | None) -> tuple[dict[int, bool], RoomState, str]:
    s = cfg.settings
    order = list(room.order)
    if st.shift_day is None:
        st = replace(st, shift_day=today)
    elif st.shift_day != today:
        st = replace(st, shift_day=today, lead_shift=(st.lead_shift + 1) % len(order) if s.rotate else st.lead_shift)
    if s.rotate:
        k = st.lead_shift % len(order)
        order = order[k:] + order[:k]
    arrow = " → ".join(str(n) for n in order)
    if d is None or not d.demand:
        st = replace(st, added=0, behind_since=None)
        return {n: False for n in order}, st, _stale_why(raw, now) if d is None else f"{room.name} at target"
    behind = _behind(d)
    added, since = st.added, st.behind_since
    if behind is not None and behind > s.add_below:
        since = since if since is not None else now
        if now - since >= s.add_after_s and room.most_open + added < len(order):
            added, since = added + 1, now
    else:
        since = None
        if added > 0:
            added -= 1
    count = min(len(order), room.most_open + added)
    st = replace(st, added=added, behind_since=since)
    lag = f"{behind:.1f} °C below target" if behind is not None else "wants heat"
    why = f"{room.name} {lag} · first {count} in order {arrow}"
    return {n: i < count for i, n in enumerate(order)}, st, why


def shared_wants(sh: Shared, rooms: list[Room], demands: dict[str, Demand], now: float,
                 keep: frozenset[str] | set[str] = frozenset()) -> tuple[bool, str, str | None, str | None]:
    live = {r.id: fresh(demands.get(r.id), now) for r in rooms}
    names = {r.id: r.name for r in rooms}
    with_t = {rid: d.temperature - d.target for rid, d in live.items()
              if d is not None and d.temperature is not None and d.target is not None}
    kept = [r.id for r in rooms if r.id in keep and live[r.id] is not None and live[r.id].demand]
    if kept:
        over = next((rid for rid, delta in with_t.items() if delta > sh.margin), None)
        if over is not None:
            return False, (f"{names[over]} {with_t[over]:.1f} °C over target, more than the "
                           f"{sh.margin:g} °C margin"), None, over
        return True, f"{' and '.join(names[k] for k in kept)} kept warm all season", None, None
    if not with_t:
        return False, "No room on this loop reports a temperature", None, None
    auto_opener = min(with_t, key=with_t.get)
    auto_closer = max(with_t, key=with_t.get)
    if sh.roles == "chosen":
        opener = sh.opener if sh.opener in with_t else auto_opener
        closer = sh.closer if sh.closer in with_t else auto_closer
    else:
        opener, closer = auto_opener, auto_closer
    over = next((rid for rid, delta in with_t.items() if delta > sh.margin), None)
    if over is not None:
        return False, (f"{names[over]} {with_t[over]:.1f} °C over target, more than the "
                       f"{sh.margin:g} °C margin"), opener, closer
    wants = live[opener] is not None and live[opener].demand and with_t[opener] < 0
    if wants and with_t[closer] >= 0:
        return False, f"{names[closer]} reached its target", opener, closer
    if wants:
        return True, f"Opened by {names[opener]}, the coldest room", opener, closer
    return False, f"{names[opener]} at target", opener, closer


def _always(cfg: Config, n: int, rooms: list[Room], demands: dict[str, Demand], now: float,
            prev: dict[int, bool | None]) -> tuple[bool, str]:
    margin = cfg.settings.always_margin
    over = []
    for r in rooms:
        d = fresh(demands.get(r.id), now)
        if d is not None and d.temperature is not None and d.target is not None:
            over.append((d.temperature - d.target, r.name))
    if over:
        delta, name = max(over)
        if delta > margin:
            return False, f"{name} {delta:.1f} °C over target, more than the {margin:g} °C margin · reopens at target"
        if prev.get(n) is False and delta > 0:
            return False, f"{name} {delta:.1f} °C over target · reopens at target"
    return True, "Always open in the heating season"


def room_wants(cfg: Config, demands: dict[str, Demand], states: dict[str, RoomState], now: float, today: str,
               keep: frozenset[str] | set[str] = frozenset(), prev: dict[int, bool | None] | None = None
               ) -> tuple[dict[int, bool | None], dict[str, RoomState], dict[int, str]]:
    wants: dict[int, bool | None] = {}
    reasons: dict[int, str] = {}
    new_states = dict(states)
    done: set[str] = set()
    for n, loop in cfg.loops.items():
        rooms = [cfg.rooms[r] for r in loop.rooms if r in cfg.rooms]
        if not rooms:
            wants[n] = None
            continue
        if loop.always_open:
            wants[n], reasons[n] = _always(cfg, n, rooms, demands, now, prev or {})
            continue
        if len(rooms) >= 2:
            want, why, _, _ = shared_wants(cfg.shared.get(n) or Shared(n), rooms, demands, now, keep)
            wants[n], reasons[n] = want, why
            continue
        room = rooms[0]
        raw = demands.get(room.id)
        d = fresh(raw, now)
        if len(room.order) > 1:
            if room.id in done:
                continue
            done.add(room.id)
            # A shared loop is decided by its rooms together, an always-open loop on its own:
            # neither takes a place in this room's order.
            own = [m for m in room.order if len(cfg.loops[m].rooms) < 2 and not cfg.loops[m].always_open]
            if not own:
                continue
            mine = replace(room, order=own, most_open=min(max(room.most_open, 1), len(own)))
            w, st, why = _multi(cfg, mine, d, new_states.get(room.id, RoomState()), now, today, raw)
            new_states[room.id] = st
            for m, v in w.items():
                wants[m], reasons[m] = v, why
            continue
        if d is None:
            wants[n], reasons[n] = False, _stale_why(raw, now)
        elif d.demand:
            behind = _behind(d)
            wants[n] = True
            reasons[n] = f"{room.name} {behind:.1f} °C below target" if behind is not None and behind > 0 else f"{room.name} wants heat"
        else:
            wants[n], reasons[n] = False, f"{room.name} at target"
    return wants, new_states, reasons
