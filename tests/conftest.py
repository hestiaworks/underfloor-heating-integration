"""pytest-homeassistant-custom-component needs custom integrations enabled."""

import asyncio

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(request):
    """Custom integrations on; the recorder first, for tests marked `recorder`."""
    if request.node.get_closest_marker("recorder"):
        request.getfixturevalue("recorder_mock")
    request.getfixturevalue("enable_custom_integrations")
    yield


@pytest.fixture(autouse=True, scope="session")
def _start_the_dns_resolvers_thread():
    """Let pycares start its thread before any test counts the threads."""
    try:
        import pycares
    except ImportError:
        yield
        return
    channel = pycares.Channel()
    try:
        yield
    finally:
        channel.cancel()


class FakeHouse:
    """Six relays, the manifold sensors and switch services that flip them.

    Every service call is recorded in `calls` as (service, entity_id), so a
    test can prove that nothing was written.
    """

    def __init__(self, hass, relays: dict[int, bool]) -> None:
        self.hass = hass
        self.calls: list[tuple[str, str]] = []
        self.relays = dict(relays)
        for n, on in relays.items():
            hass.states.async_set(self.entity(n), "on" if on else "off", {"friendly_name": f"Relay {n}"})
        self.set_supply(38.0)
        self.set_return(32.0)

        self.delay = 0.0  # seconds before the board reports a write back, like Zigbee2MQTT

        async def handle(call):
            ids = call.data["entity_id"]
            for entity_id in [ids] if isinstance(ids, str) else ids:
                self.calls.append((call.service, entity_id))
                state = hass.states.get(entity_id)
                if state is None or state.state == "unavailable":
                    continue
                value = "on" if call.service == "turn_on" else "off"
                if self.delay:
                    async def report(eid=entity_id, v=value, attrs=state.attributes):
                        await asyncio.sleep(self.delay)
                        hass.states.async_set(eid, v, attrs)
                    hass.async_create_task(report())
                else:
                    hass.states.async_set(entity_id, value, state.attributes)

        hass.services.async_register("switch", "turn_on", handle)
        hass.services.async_register("switch", "turn_off", handle)

    @staticmethod
    def entity(n: int) -> str:
        return f"switch.under_floor_heating_relay_{n}"

    def relay(self, n: int) -> str:
        return self.hass.states.get(self.entity(n)).state

    def flip(self, n: int, on: bool) -> None:
        self.hass.states.async_set(self.entity(n), "on" if on else "off")

    def unavailable(self, n: int) -> None:
        self.hass.states.async_set(self.entity(n), "unavailable")

    def available(self, n: int, on: bool) -> None:
        self.hass.states.async_set(self.entity(n), "on" if on else "off")

    def set_supply(self, value) -> None:
        self.hass.states.async_set("sensor.under_floor_heating_temperature_supply",
                                   "unavailable" if value is None else str(value), {"unit_of_measurement": "°C"})

    def set_return(self, value) -> None:
        self.hass.states.async_set("sensor.under_floor_heating_temperature_return",
                                   "unavailable" if value is None else str(value), {"unit_of_measurement": "°C"})


@pytest.fixture
def house(hass, socket_enabled):
    """Today's house: relays 2, 3, 4 on (closed), 1, 5, 6 off (open)."""
    return FakeHouse(hass, {1: False, 2: True, 3: True, 4: True, 5: False, 6: False})


@pytest.fixture
async def ufh(hass, house):
    """The integration set up against the fake house; unloaded afterwards."""
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.underfloor_heating.const import DOMAIN

    entry = MockConfigEntry(domain=DOMAIN, title="Underfloor heating", unique_id=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    yield entry
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
