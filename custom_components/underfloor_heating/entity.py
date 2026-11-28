"""What every underfloor entity shares: the device, and updating on each pass."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, SIGNAL_UPDATE


class UfhEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, runtime, suffix: str, name: str) -> None:
        self.runtime = runtime
        self._attr_unique_id = f"{runtime.entry.entry_id}_{suffix}"
        self._attr_name = name
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, runtime.entry.entry_id)},
                                            name="Underfloor heating", model="Manifold · 6 loops")

    @property
    def coordinator(self):
        return self.runtime.coordinator

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_UPDATE, self.async_write_ha_state))
