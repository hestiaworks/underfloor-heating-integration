"""The Linked modules section (canvas v67): the Links kit, shared word for word by the three pages."""

from pathlib import Path

SOURCE = (Path(__file__).parents[1] / "custom_components/underfloor_heating/frontend/underfloor-heating-page.js").read_text()
KIT = SOURCE[SOURCE.index("// Links kit"):SOURCE.index("\nclass ", SOURCE.index("class LinksKit") + 5)]


def test_the_section_says_what_the_canvas_says():
    for words in (
        "Linked modules <span class=\"est\">— what each module sends and receives</span>",
        "Only admins can change this link",
        "Rooms that want heat ask the Boiler for it every minute. The Boiler picks the flow temperature; the warmest request wins.",
        "While any loop is open, Underfloor heating asks the Boiler for the floor’s water temperature.",
        "Room Thermostat tells each loop’s areas when they want heat. With no news for 10 min a loop counts as no demand and closes.",
        "Not linked: nothing flows between the two. Link them to start.",
        "is not installed in Home Assistant. Install it from HACS, then link it here.",
        "or newer (installed: ${m.version}). Nothing flows until it is updated.",
        "Only a Home Assistant admin can link or unlink them.",
        "Keep linked", "How to install", "Update in HACS",
        '{ linked: "Linked", none: "Not linked", missing: "Not installed", update: "Update needed" }',
    ):
        assert words in KIT, words


def test_unlink_waits_for_the_confirm():
    # The row's Unlink only opens the confirm; only the confirm's Unlink unlinks.
    assert '["Unlink", "btn sm quiet", "lk-ask"]' in KIT
    assert 'act === "lk-ask") { this.confirm = v;' in KIT
    assert 'data-act="lk-unlink"' in KIT and KIT.count("this.unlink(v)") == 1


def test_the_page_draws_and_loads_the_section():
    assert "${LK_STYLES}" in SOURCE and "this._lk.html()" in SOURCE and "this._lk.watch(" in SOURCE
    assert 'if (act.startsWith("lk-")) { this._lk.click(act, v); return; }' in SOURCE
    assert 'new LinksKit({ self: "ufh"' in SOURCE
    assert "link_key" not in KIT and "keyed" not in KIT


def test_the_old_link_rows_are_gone():
    assert 'const linkRow' not in SOURCE
