"""The services other heating modules and the page call (heating-modules contract)."""

from __future__ import annotations

import math
from collections.abc import Callable

import voluptuous as vol
from awesomeversion import AwesomeVersion
from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntry, ConfigEntryChange
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from .const import DOMAIN, MIN_VERSIONS, MODULE_NAMES, SIGNAL_UPDATE
from .decide import Demand


def _finite(value) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise vol.Invalid("must be a finite number")
    return number


LINK_SCHEMA = vol.Schema({vol.Required("domain"): cv.string, vol.Required("entry_id"): cv.string,
                          vol.Required("version"): cv.string})
UNLINK_SCHEMA = vol.Schema({vol.Required("domain"): cv.string})
DEMAND_SCHEMA = vol.Schema({
    vol.Required("room"): cv.string,
    vol.Required("demand"): cv.boolean,
    vol.Optional("temperature"): vol.Any(None, _finite),
    vol.Optional("target"): vol.Any(None, _finite),
    vol.Optional("window_open", default=False): cv.boolean,
    vol.Optional("frost", default=False): cv.boolean,
})
LOOP_SCHEMA = vol.Schema({vol.Required("loop"): vol.All(vol.Coerce(int), vol.Range(min=1, max=6)),
                          vol.Required("mode"): vol.In(["auto", "open", "closed"])})


def _runtime(hass: HomeAssistant):
    from . import runtime_of

    runtime = runtime_of(hass)
    if runtime is None:
        raise ServiceValidationError("Underfloor heating is not set up")
    return runtime


async def own_version(hass: HomeAssistant) -> str:
    return str((await async_get_integration(hass, DOMAIN)).version)


def relay_heaters(hass: HomeAssistant, relays: list[str]) -> list[str]:
    """Room Thermostat rooms that list one of our relays as a heater: the two would fight."""
    out = []
    for entry in er.async_get(hass).entities.values():
        if entry.platform != "room_thermostat" or entry.domain != "climate":
            continue
        state = hass.states.get(entry.entity_id)
        if state is not None and set(state.attributes.get("heaters") or []) & set(relays):
            out.append(state.attributes.get("friendly_name") or entry.entity_id)
    return out


async def _link(hass: HomeAssistant, call: ServiceCall) -> dict:
    from .store import Link

    runtime = _runtime(hass)
    domain, version = call.data["domain"], call.data["version"]
    minimum = MIN_VERSIONS.get(domain)
    if minimum is None:
        raise ServiceValidationError(f"Underfloor heating does not know how to link to {domain}")
    if AwesomeVersion(version) < AwesomeVersion(minimum):
        raise ServiceValidationError(f"Update {MODULE_NAMES.get(domain, domain)} to {minimum} or later to link")
    if domain == "room_thermostat":
        rooms = relay_heaters(hass, [loop.relay for loop in runtime.store.config.loops.values()])
        if rooms:
            raise ServiceValidationError(
                f"Remove the underfloor relays from {', '.join(rooms)}'s heaters in Room Thermostat first")
    runtime.store.links[domain] = Link(call.data["entry_id"], version)
    await runtime.store.async_save_now()
    await runtime.coordinator.evaluate("linked")
    return {"entry_id": runtime.entry.entry_id, "version": await own_version(hass)}


async def unlink(runtime, domain: str) -> None:
    runtime.store.links.pop(domain, None)
    if domain == "room_thermostat":
        # Room Thermostat's demands go; areas on their own sensors keep theirs.
        for room in [r for r in runtime.coordinator.demands if not r.startswith("area:")]:
            del runtime.coordinator.demands[room]
    await runtime.store.async_save_now()
    await runtime.coordinator.evaluate("unlinked")


async def _unlink(hass: HomeAssistant, call: ServiceCall) -> dict:
    await unlink(_runtime(hass), call.data["domain"])
    return {"unlinked": call.data["domain"]}


async def _set_room_demand(hass: HomeAssistant, call: ServiceCall) -> None:
    runtime = _runtime(hass)
    if "room_thermostat" not in runtime.store.links:
        raise ServiceValidationError("Room Thermostat is not linked to Underfloor heating")
    d = call.data
    demand = Demand(d["room"], d["demand"], d.get("temperature"), d.get("target"), d["window_open"], d["frost"],
                    dt_util.utcnow().timestamp())
    # Never make the caller wait for relays.
    hass.async_create_task(runtime.coordinator.set_demand(demand))
    runtime.store.heard.add(d["room"])


async def _set_loop(hass: HomeAssistant, call: ServiceCall) -> None:
    await _runtime(hass).coordinator.set_loop(call.data["loop"], call.data["mode"])


@callback
def async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, "link"):
        return

    def bind(handler, admin: bool = False):
        async def run(call: ServiceCall):
            if admin and call.context.user_id:
                user = await hass.auth.async_get_user(call.context.user_id)
                if user is None or not user.is_admin:
                    raise Unauthorized(context=call.context)
            return await handler(hass, call)
        return run

    hass.services.async_register(DOMAIN, "link", bind(_link, admin=True), schema=LINK_SCHEMA,
                                 supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "unlink", bind(_unlink, admin=True), schema=UNLINK_SCHEMA,
                                 supports_response=SupportsResponse.ONLY)
    # Every service refuses a non-admin user; other modules and automations call with no user.
    hass.services.async_register(DOMAIN, "set_room_demand", bind(_set_room_demand, admin=True), schema=DEMAND_SCHEMA)
    hass.services.async_register(DOMAIN, "set_loop", bind(_set_loop, admin=True), schema=LOOP_SCHEMA)


def watch_linked_entries(hass: HomeAssistant, runtime) -> Callable[[], None]:
    """Drop a link on its own when the linked module's config entry is removed."""

    @callback
    def changed(change: ConfigEntryChange, entry: ConfigEntry) -> None:
        if change is not ConfigEntryChange.REMOVED:
            return
        for domain, link in list(runtime.store.links.items()):
            if link.entry_id == entry.entry_id:
                hass.async_create_task(unlink(runtime, domain))

    return async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, changed)
