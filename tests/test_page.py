"""The page file: the element Home Assistant looks for, served with the right cache key."""

import json
from pathlib import Path

from custom_components.underfloor_heating.const import PAGE_COMPONENT, PAGE_MODULE_URL, VERSION

ROOT = Path(__file__).parent.parent / "custom_components/underfloor_heating"


def test_it_defines_the_element_home_assistant_looks_for():
    assert f'"ha-panel-{PAGE_COMPONENT}"' in (ROOT / "frontend/underfloor-heating-page.js").read_text()


def test_the_cache_key_follows_the_manifest():
    manifest = json.loads((ROOT / "manifest.json").read_text())
    assert VERSION == manifest["version"]
    assert PAGE_MODULE_URL.endswith(f"?v={manifest['version']}")
