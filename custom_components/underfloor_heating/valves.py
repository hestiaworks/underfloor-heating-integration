"""Relays and valves. The page always speaks of the valve, never the relay.

A normally open (NO) actuator lets water through without power, so relay on =
loop closed; normally closed (NC) is the reverse. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .const import RESEND_GAP_S

ValveState = Literal["open", "opening", "closed", "closing", "unknown"]


def relay_on(open_: bool, valve_type: str) -> bool:
    return open_ if valve_type == "nc" else not open_


def relay_means_open(relay: bool, valve_type: str) -> bool:
    return relay if valve_type == "nc" else not relay


@dataclass(frozen=True)
class ValveTrack:
    sent_open: bool | None  # what was last written; None before the first write
    sent_at: float | None
    mismatch_since: float | None  # when the relay started disagreeing with what was sent


def reported(track: ValveTrack, relay: bool | None, valve_type: str, now: float,
             actuator_s: float, mismatch_s: float) -> ValveState:
    if relay is None:
        return "unknown"
    is_open = relay_means_open(relay, valve_type)
    if track.sent_open is None:
        return "open" if is_open else "closed"
    moving = "opening" if track.sent_open else "closing"
    if is_open != track.sent_open:
        if track.mismatch_since is not None and now - track.mismatch_since >= mismatch_s:
            return "unknown"
        return moving
    if track.sent_at is not None and now - track.sent_at < actuator_s:
        return moving
    return "open" if is_open else "closed"


def needs_resend(track: ValveTrack, relay: bool | None, valve_type: str, now: float,
                 mismatch_s: float, last_resend_at: float | None) -> bool:
    if relay is None or track.sent_open is None or track.mismatch_since is None:
        return False
    if relay_means_open(relay, valve_type) == track.sent_open:
        return False
    if now - track.mismatch_since < mismatch_s:
        return False
    return last_resend_at is None or now - last_resend_at >= RESEND_GAP_S
