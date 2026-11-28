"""Underfloor heating: the manifold's loops, its pump and the supply guard."""

from __future__ import annotations

from dataclasses import dataclass

from dataclasses import replace

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import DOMAIN, LOOPS
from .coordinator import UfhCoordinator
from .page import async_register_page, async_setup_page_assets, async_unregister_page
from .services import async_register_services, watch_linked_entries
from .store import UfhStore

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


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
    if entry.data and not store.setup.get("hardware_from_flow"):
        # The relays and sensors chosen when the module was added.
        cfg = store.config
        loops = {n: replace(cfg.loops[n], relay=entry.data.get(f"relay_{n}", cfg.loops[n].relay)) for n in LOOPS}
        store.config = replace(cfg, loops=loops, supply=entry.data.get("supply", cfg.supply),
                               ret=entry.data.get("return", cfg.ret))
        store.setup["hardware_from_flow"] = True
    coordinator = UfhCoordinator(hass, entry, store)
    runtime = Runtime(entry, store, coordinator)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime
    await coordinator.async_start()
    async_register_services(hass)
    if not hass.data.get(f"{DOMAIN}_ws"):
        from .websocket import async_register as async_register_websocket

        async_register_websocket(hass)
        await async_setup_page_assets(hass)
        hass.data[f"{DOMAIN}_ws"] = True
    async_register_page(hass)
    entry.async_on_unload(watch_linked_entries(hass, runtime))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        runtime: Runtime = hass.data[DOMAIN].pop(entry.entry_id)
        await runtime.coordinator.async_stop()
        async_unregister_page(hass)
    return ok
