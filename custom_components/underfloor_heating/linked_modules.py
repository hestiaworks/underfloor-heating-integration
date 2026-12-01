"""The Linked modules section (heating-modules contract): another module as the page shows it.

Each module keeps its own copy of this file (contract principle 3: no module
imports another's Python).
"""

from __future__ import annotations

from typing import Any

from awesomeversion import AwesomeVersion
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_custom_components


def _older(version: str, than: str | None) -> bool:
    return bool(than) and AwesomeVersion(version) < AwesomeVersion(than)


async def peer(hass: HomeAssistant, domain: str, linked: bool, *, link_min: str | None = None,
               flow_min: str | None = None, newer: tuple[str, str] | None = None) -> dict[str, Any]:
    """state: linked · none (installed, not linked) · missing (not installed) · update.

    `update` only when the version gap stops something flowing: older than `flow_min`
    (nothing it sends or takes works), or not linked and older than `link_min` (it cannot be
    linked). A linked module that is merely older than `newer` stays linked, with `newer`
    saying what updating adds. `version` is the one installed now, read from the loader."""
    integration = (await async_get_custom_components(hass)).get(domain)
    version = str(integration.version) if integration is not None and integration.version else None
    needs = None
    if version is None:
        state = "missing"
    elif _older(version, flow_min):
        state, needs = "update", flow_min
    elif not linked and _older(version, link_min):
        state, needs = "update", link_min
    else:
        state = "linked" if linked else "none"
    adds = None
    if state == "linked" and newer and _older(version, newer[0]):
        adds = {"version": newer[0], "what": newer[1]}
    return {"domain": domain, "state": state, "version": version, "needs": needs, "newer": adds}
