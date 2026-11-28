"""Underfloor heating: the manifold's loops, its pump and the supply guard."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import UfhCoordinator
from .store import UfhStore


@dataclass
class Runtime:
    entry: ConfigEntry
    store: UfhStore
    coordinator: UfhCoordinator


def runtime_of(hass: HomeAssistant) -> Runtime | None:
    entries = hass.data.get(DOMAIN) or {}
    return next(iter(entries.values()), None)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    store = UfhStore(hass)
    await store.async_load()
    coordinator = UfhCoordinator(hass, entry, store)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = Runtime(entry, store, coordinator)
    await coordinator.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    runtime: Runtime = hass.data[DOMAIN].pop(entry.entry_id)
    await runtime.coordinator.async_stop()
    return True
