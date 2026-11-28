"""From a relay to a valve: what was sent, what the board says, what the valve is doing."""

from custom_components.underfloor_heating.valves import ValveTrack, needs_resend, relay_means_open, relay_on, reported


def test_normally_open_mapping():
    assert relay_on(True, "no") is False and relay_on(False, "no") is True
    assert relay_on(True, "nc") is True and relay_on(False, "nc") is False
    assert relay_means_open(False, "no") is True and relay_means_open(True, "nc") is True


def test_opening_then_open():
    t = 1000.0
    track = ValveTrack(sent_open=True, sent_at=t, mismatch_since=None)
    assert reported(track, False, "no", t + 10, 180, 60) == "opening"
    assert reported(track, False, "no", t + 180, 180, 60) == "open"
    closing = ValveTrack(sent_open=False, sent_at=t, mismatch_since=None)
    assert reported(closing, True, "no", t + 100, 180, 60) == "closing"
    assert reported(closing, True, "no", t + 200, 180, 60) == "closed"


def test_never_sent_reads_the_relay():
    assert reported(ValveTrack(None, None, None), True, "no", 0, 180, 60) == "closed"
    assert reported(ValveTrack(None, None, None), False, "no", 0, 180, 60) == "open"


def test_unavailable_is_unknown():
    assert reported(ValveTrack(True, 0, None), None, "no", 500, 180, 60) == "unknown"


def test_mismatch_after_60s_is_unknown():
    t = 1000.0
    track = ValveTrack(sent_open=True, sent_at=t, mismatch_since=t)
    assert reported(track, True, "no", t + 59, 180, 60) == "opening"
    assert reported(track, True, "no", t + 61, 180, 60) == "unknown"


def test_resend_rate_limited():
    t = 1000.0
    track = ValveTrack(sent_open=True, sent_at=t, mismatch_since=t)
    assert needs_resend(track, True, "no", t + 30, 60, None) is False
    assert needs_resend(track, True, "no", t + 61, 60, None) is True
    assert needs_resend(track, True, "no", t + 90, 60, t + 61) is False
    assert needs_resend(track, True, "no", t + 122, 60, t + 61) is True
    assert needs_resend(track, False, "no", t + 122, 60, None) is False  # agrees
    assert needs_resend(track, None, "no", t + 122, 60, None) is False  # unavailable: written when it returns
