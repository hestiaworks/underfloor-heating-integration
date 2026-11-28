"""Manifold readings, the heat estimate, the status and each loop's valve and flow."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfPower, UnitOfTemperature

from .const import DOMAIN
from .entity import UfhEntity
from .heat import loop_flow
from .model import floor_minimum


async def async_setup_entry(hass, entry, add) -> None:
    runtime = hass.data[DOMAIN][entry.entry_id]
    c = runtime.coordinator
    entities = [
        Temperature(runtime, "supply_temperature", "Supply temperature", lambda: c.supply),
        Temperature(runtime, "return_temperature", "Return temperature", lambda: c.ret),
        HeatOutput(runtime), FloorMinimum(runtime), Status(runtime),
    ]
    for n in sorted(runtime.store.config.loops):
        entities += [Valve(runtime, n), Flow(runtime, n)]
    add(entities)


class Temperature(UfhEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, runtime, suffix, name, read) -> None:
        super().__init__(runtime, suffix, name)
        self._read = read

    @property
    def native_value(self):
        return self._read()


class HeatOutput(UfhEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:heating-coil"

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "heat_output", "Heat output ≈")

    @property
    def native_value(self):
        kw = self.coordinator.heat()
        return round(kw, 2) if kw is not None else None


class FloorMinimum(UfhEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "floor_minimum", "Floor minimum requested")

    @property
    def native_value(self):
        c = self.coordinator
        return floor_minimum(self.runtime.store.config.settings) if c.request_at is not None else 0


class Status(UfhEntity, SensorEntity):
    _attr_icon = "mdi:radiator"

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "status", "Status")

    @property
    def native_value(self):
        return self.coordinator.status()


class Valve(UfhEntity, SensorEntity):
    _attr_icon = "mdi:valve"

    def __init__(self, runtime, n: int) -> None:
        super().__init__(runtime, f"loop_{n}_valve", f"Loop {n} valve")
        self.n = n

    @property
    def native_value(self):
        return self.coordinator.valves.get(self.n, "unknown")

    @property
    def extra_state_attributes(self):
        store, c = self.runtime.store, self.coordinator
        loop, st = store.config.loops[self.n], store.loops.get(self.n)
        v = c.verdicts.get(self.n)
        return {
            "name": loop.name, "rooms": list(loop.rooms),
            "room_names": [store.config.rooms[r].name if r in store.config.rooms else r for r in loop.rooms],
            "wanted": None if v is None else ("open" if v.open else "closed"),
            "reason": None if v is None else v.reason,
            "manual": st is not None and (st.mode == "manual" or st.hold is not None),
        }


class Flow(UfhEntity, SensorEntity):
    _attr_native_unit_of_measurement = "L/min"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:water-pump"

    def __init__(self, runtime, n: int) -> None:
        super().__init__(runtime, f"loop_{n}_flow", f"Loop {n} flow ≈")
        self.n = n

    @property
    def native_value(self):
        c = self.coordinator
        loop = self.runtime.store.config.loops[self.n]
        if loop.flow_alone is None:
            return None
        if c.valves.get(self.n) not in ("open", "opening"):
            return 0
        f = c.flows().get(self.n)
        return round(f, 2) if f is not None else None
