"""The decision log: every loop change with its reason, on the page and in the logbook."""

from __future__ import annotations

from homeassistant.components.logbook import async_log_entry
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .store import Entry, UfhStore


def log_decision(hass: HomeAssistant, store: UfhStore, what: str, why: str, loop: int | None = None,
                 open_: bool | None = None, now: float | None = None) -> None:
    t = dt_util.utcnow().timestamp() if now is None else now
    store.add_log(Entry(t, what, why, "Underfloor", loop, open_), now=t)
    store.schedule_save()
    if "logbook" in hass.config.components:
        async_log_entry(hass, "Underfloor heating", f"{what}. {why}" if why else what, domain=DOMAIN)
