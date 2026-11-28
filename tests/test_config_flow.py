"""Adding the module: the relays and sensors, prefilled with the house's."""

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

from custom_components.underfloor_heating.const import DOMAIN


async def test_config_flow_prefills_and_creates(hass, house):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    schema = {str(k): k.default() for k in result["data_schema"].schema}
    assert schema["relay_1"] == "switch.under_floor_heating_relay_1"
    assert schema["supply"] == "sensor.under_floor_heating_temperature_supply"
    bad = dict(schema, relay_3="switch.nope")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], bad)
    assert result["type"] is FlowResultType.FORM and result["errors"] == {"relay_3": "not_found"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], schema)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["relay_6"] == "switch.under_floor_heating_relay_6"
