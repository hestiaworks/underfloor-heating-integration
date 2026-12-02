"""The page's header on a phone, as drawn in the "Module header" design.

One line: ☰ (‹ on setup and a guide), the name, its status and at most one
icon (Set up, while setup is unfinished). Save and Revert leave the header for
a bar at the bottom of the screen that is there only while it has something to
say. The header and the tabs stay at the top together. On a desk none of it
shows and the header is as it was.
"""

import re
from pathlib import Path

import pytest

PAGE = Path(__file__).parent.parent / "custom_components/underfloor_heating/frontend/underfloor-heating-page.js"


@pytest.fixture(scope="module")
def source() -> str:
    return PAGE.read_text()


def method(source: str, name: str) -> str:
    start = source.index(f"\n  {name}(") + 1
    return source[start:source.index("\n  }\n", start)]


def block(source: str, start: int) -> str:
    """The rule block opening at the first { from start, braces matched."""
    depth, i = 0, source.index("{", start)
    while True:
        depth += {"{": 1, "}": -1}.get(source[i], 0)
        if depth == 0:
            return source[start:i + 1]
        i += 1


@pytest.fixture(scope="module")
def header_css(source) -> str:
    start = source.index("/* ===== phone header")
    return source[start:source.index("\n}\n", start) + 2]


@pytest.fixture(scope="module")
def phone_css(header_css) -> str:
    return block(header_css, header_css.index("@container page (max-width:760px){"))


def test_the_bar_offers_home_assistants_menu(source):
    bar = method(source, "_appbar")
    assert 'data-act="ha-menu" aria-label="Open Home Assistant menu">${BAR_ICONS.menu}</button>' in bar
    main = bar[bar.index('data-act="ha-menu"'):]
    assert main.index('class="mark"') < main.index('class="appname"')
    click = method(source, "_click")
    assert 'if (act === "ha-menu") { this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true })); return; }' in click


def test_on_a_phone_the_header_is_one_line_of_52px_plus_the_notch(phone_css):
    assert re.search(r"\.appbar\{min-height:calc\(52px \+ env\(safe-area-inset-top, 0px\)\);[^}]*flex-wrap:nowrap", phone_css)
    assert re.search(r"\.bar-icon\{display:flex;[^}]*width:44px;height:44px", phone_css)
    assert ".appbar .mark{margin-right:6px}" in phone_css
    assert ".appname{font:700 18px/1.2 Barlow;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}" in phone_css
    assert ".appbar .status{padding:4px 8px;" in phone_css


def test_setup_and_a_guide_go_back_with_the_module_over_the_page(source, phone_css):
    bar = method(source, "_appbar")
    assert 'class="bar-icon" data-act="${act}" aria-label="Back to Underfloor heating">${BAR_ICONS.back}</button>' in bar
    assert bar.count('${back("guide-done")}') == 1 and bar.count('${back("setup-exit")}') == 1
    # Close and Finish later do what ‹ does; a phone keeps only ‹.
    assert '<button class="btn quiet hide-sm" data-act="guide-done">Close</button>' in bar
    assert '<button class="btn quiet hide-sm" data-act="setup-exit">Finish later</button>' in bar
    assert ".appbar > .back{display:none}" in phone_css
    assert ".appbar .crumb{flex-direction:column;align-items:flex-start;gap:2px;min-width:0}" in phone_css
    assert ".appbar .crumb a{font:600 11px/1 Barlow;letter-spacing:.12em;text-transform:uppercase;" in phone_css
    assert ".appbar .crumb .sep{display:none}" in phone_css


def test_set_up_is_the_bars_one_icon_and_keeps_its_words_on_a_desk(source, header_css, phone_css):
    bar = method(source, "_appbar")
    assert 'class="btn bar-action" data-act="setup-open" aria-label="${setupLabel}">${BAR_ICONS.setup}<span class="bar-label">${setupLabel}</span></button>' in bar
    assert ".bar-icon,.bar-action > svg{display:none}" in header_css.replace(phone_css, "")
    assert re.search(r"\.bar-action\{width:44px;height:44px;", phone_css)
    assert ".bar-label{display:none}" in phone_css


def test_header_and_tabs_stay_together_at_the_top(source, phone_css):
    render = method(source, "_render")
    assert 'const chrome = `<div class="chrome">${this._appbar()}${this._s.setup ? "" : this._tabs()}</div>`;' in render
    assert ".chrome{position:sticky;top:0;z-index:10;background:var(--canvas)}" in phone_css


def test_the_save_controls_are_one_bar_that_rests_when_there_is_nothing_to_say(source):
    bar = method(source, "_saveBar")
    assert "const idle = !n && !saved && !fe;" in bar
    assert 'return `<div class="save-bar${idle ? " idle" : ""}">${state}' in bar
    assert bar.rstrip().endswith("</div>`;")


def test_typing_brings_the_bar_up_without_a_render(source):
    # The in-place path while typing: it never re-renders, so it must move the bar itself, and
    # make the room for it under the page.
    refresh = method(source, "_refreshSaveBar")
    assert 'st.closest(".save-bar")?.classList.toggle("idle", !n);' in refresh
    assert 'st.closest(".bp")?.classList.toggle("save-room", !!n);' in refresh


def test_the_page_keeps_room_for_the_bar_only_while_it_is_up(source, phone_css):
    assert "this._saveRoom = !idle;" in method(source, "_saveBar")
    render = method(source, "_render")
    # The header is drawn before .bp's class is written, or the class would lag a render behind.
    assert render.index("this._saveRoom = false;") < render.index("const chrome = ") < render.index('<div class="bp${this._saveRoom ? " save-room" : ""}">')
    assert ".bp.save-room main{padding-bottom:calc(88px + env(safe-area-inset-bottom, 0px))}" in phone_css
    # Not :has(): WebKit did not restyle the page when the bar came and went.
    assert ":has(.save-bar" not in phone_css


def test_on_a_phone_the_save_bar_sits_at_the_bottom(phone_css):
    assert re.search(r"\.save-bar\{position:fixed;left:0;right:0;bottom:0;[^}]*"
                     r"padding:10px 16px calc\(10px \+ env\(safe-area-inset-bottom, 0px\)\);"
                     r"background:var\(--surface\);border-top:1px solid var\(--line\)\}", phone_css)
    assert ".save-bar.idle{display:none}" in phone_css
    assert ".save-bar .btn{flex:none;height:44px}" in phone_css
    assert re.search(r"\.save-bar \.save-state[^{]*\{display:block;flex:1;", phone_css)


def test_on_a_desk_none_of_it_shows(header_css, phone_css):
    desk = header_css.replace(phone_css, "")
    assert ".bar-icon,.bar-action > svg{display:none}" in desk
    assert ".save-bar{display:flex;align-items:center;gap:12px}" in desk
    for phone_only in ("position:fixed", "position:sticky", ".idle", "save-room", "52px"):
        assert phone_only not in desk
