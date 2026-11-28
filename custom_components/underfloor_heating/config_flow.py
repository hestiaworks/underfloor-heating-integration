"""Add the manifold: which relays open the six loops, which sensors sit on it."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DEFAULT_RELAYS, DEFAULT_RETURN, DEFAULT_SUPPLY, DOMAIN, LOOPS


class UfhConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors: dict[str, str] = {}
        values = user_input or {**{f"relay_{n}": DEFAULT_RELAYS[n] for n in LOOPS},
                                "supply": DEFAULT_SUPPLY, "return": DEFAULT_RETURN}
        if user_input is not None:
            errors = {k: "not_found" for k, v in user_input.items() if self.hass.states.get(v) is None}
            if not errors:
                return self.async_create_entry(title="Underfloor heating", data=user_input)
        schema = vol.Schema({vol.Required(k, default=v): str for k, v in values.items()})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
