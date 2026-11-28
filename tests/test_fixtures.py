"""The fake valve board behaves like the real one."""


async def test_house_switches_flip(hass, house):
    assert house.relay(2) == "on" and house.relay(1) == "off"
    await hass.services.async_call("switch", "turn_on", {"entity_id": house.entity(1)}, blocking=True)
    assert house.relay(1) == "on"
    assert house.calls == [("turn_on", "switch.under_floor_heating_relay_1")]
    house.unavailable(3)
    await hass.services.async_call("switch", "turn_off", {"entity_id": [house.entity(3)]}, blocking=True)
    assert house.relay(3) == "unavailable"
