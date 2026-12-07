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


def test_nothing_but_the_chart_kit_lays_out_the_chart_container():
    """`.ck` is every chart's box. 0.6.0 reused the name for the loop checks list and its
    two-column grid squeezed every chart into a 150 px column."""
    import re

    js = (ROOT / "frontend/underfloor-heating-page.js").read_text()
    rules = re.findall(r"(?:^|})\s*([^{}@]*?)\{([^{}]*)\}", js, re.M)
    bad = [sel.strip() for sel, body in rules
           if re.search(r"(^|,)\s*\.ck(\s*[{,+]|\s*$|\.(?!tlk|dual)[\w-]+\s*$)", sel.strip())
           and re.search(r"grid-template-columns|display\s*:", body)]
    assert bad == []


def test_the_page_follows_the_0_7_adaptive_and_always_open_loops():
    """0.7.0: no valve-limit test or try-lower; Step down after; the knob warning; hot water;
    a loop can be always open in the heating season."""
    js = (ROOT / "frontend/underfloor-heating-page.js").read_text()
    for gone in ("ask_lower_s", "ask_gain", '"valve_limit"', "Try lower every", "ad.gain", "held_since", "blocked_until"):
        assert gone not in js, gone
    for here in ("ask_down_checks", "Step down after", 'case "knob"', "ad.hot_water", '"remembered"',
                 "loops.${l.n}.always_open", "Always open in the heating season", "settings.always_margin",
                 "_orderRole("):
        assert here in js, here


def test_holding_counts_the_checks_still_to_go_and_most_open_leaves_out_always_open_loops():
    """Review of 0.7.0: "one more" was wrong with Step down after 3+; "of N" counted always-open loops."""
    js = (ROOT / "frontend/underfloor-heating-page.js").read_text()
    assert "one more and it steps down" not in js
    assert "ad.down_checks - ad.above" in js
    assert js.count("this._ownLoops(d, r)") >= 2
    assert "max: r.order.length, unit: `of ${r.order.length}`" not in js


def test_steps_today_are_compact_rows():
    """0.7.1: one row per step; on a phone the time above the change, a short reason and the full one
    under a tapped row; the last 4 until Show all. 0.7.2: no dots on the chart (they drifted off
    the recorded line); on a wide page each row is one line with the full reason."""
    js = (ROOT / "frontend/underfloor-heating-page.js").read_text()
    for here in ('data-act="ak-open"', 'data-act="ak-all"', "_askShort(", "open(?![a-z])", ".akrow{", ".akwhy{",
                 "Show all ${", "last ${SHOWN} of ${", 'aria-expanded="${open}"', '<span class="f">${esc(x.why)}</span>',
                 ".akrow .f{", ".akrow .s{display:none}"):
        assert here in js, here
    for gone in ("akdot", "ak-dot", "_askDots("):
        assert gone not in js, gone


def test_the_new_step_classes_collide_with_nothing():
    """0.6.0 broke every chart by reusing a class name: each new class has one base rule."""
    import re
    js = (ROOT / "frontend/underfloor-heating-page.js").read_text()
    for cls in ("akrow", "akwhy", "akmore", "aksum"):
        assert len(re.findall(r"(?:^|\n)\." + cls + r"\{", js)) == 1, cls
