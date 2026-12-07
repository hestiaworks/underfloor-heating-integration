"""The manifest and the brand images Home Assistant and the Marketplace read."""

import json
import struct
from pathlib import Path

ROOT = Path(__file__).parents[1] / "custom_components/underfloor_heating"
BRAND = (
    "icon.png", "icon@2x.png", "logo.png", "logo@2x.png",
    "dark_icon.png", "dark_icon@2x.png", "dark_logo.png", "dark_logo@2x.png",
)


def _manifest() -> dict:
    return json.loads((ROOT / "manifest.json").read_text())


def _png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n", f"{path.name} is not a PNG"
    return struct.unpack(">II", head[16:24])


def test_domain_and_version():
    manifest = _manifest()
    assert manifest["domain"] == "underfloor_heating"
    assert manifest["version"] == "0.7.1"
    assert manifest["config_flow"] is True


def test_dependencies():
    manifest = _manifest()
    assert {"frontend", "http"} <= set(manifest["dependencies"])
    assert {"recorder", "logbook"} <= set(manifest["after_dependencies"])


def test_every_brand_image_exists():
    missing = [name for name in BRAND if not (ROOT / "brand" / name).is_file()]
    assert missing == []


def test_icon_sizes():
    assert _png_size(ROOT / "brand/icon.png") == (256, 256)
    assert _png_size(ROOT / "brand/icon@2x.png") == (512, 512)
