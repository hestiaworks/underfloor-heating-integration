"""The pump, and one problem sensor per Problems item (heating-modules contract)."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity

from .const import DOMAIN
from .diagnostics import PROBLEM_KEYS
from .entity import UfhEntity

PROBLEM_NAMES = {
    "supply_cutoff": "Supply cut-off", "supply_high": "Supply high", "supply_sensor": "Supply sensor missing",
    "valve_unknown": "Valve state unknown", "pump_power_on": "Pump plug power-on", "manual_hold": "Loop held by hand",
    "manual_loops": "Loops set by hand", "window_pause": "Loop paused for a window",
    "standby_loop": "Loop standing by", "calibration": "Flow calibration", "setup_override": "Setup holding the loops",
}


async def async_setup_entry(hass, entry, add) -> None:
    runtime = hass.data[DOMAIN][entry.entry_id]
    add([Pump(runtime)] + [ProblemSensor(runtime, key) for key in PROBLEM_KEYS])


class Pump(UfhEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:pump"

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "pump", "Manifold pump")

    @property
    def is_on(self):
        return self.coordinator.pump_on


class ProblemSensor(UfhEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, runtime, key: str) -> None:
        super().__init__(runtime, f"problem_{key}", PROBLEM_NAMES[key])
        self.key = key

    def _problem(self):
        return next((p for p in self.coordinator.problems if p.key == self.key), None)

    @property
    def is_on(self) -> bool:
        return self._problem() is not None

    @property
    def extra_state_attributes(self):
        problem = self._problem()
        if problem is None:
            return {}
        return {"severity": problem.severity, "title": problem.title, "detail": problem.detail}
