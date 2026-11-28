"""The pump's timing, the heat estimate and the daily numbers."""

from custom_components.underfloor_heating.heat import heat_kw, loop_flow, shares
from custom_components.underfloor_heating.model import Loop
from custom_components.underfloor_heating.pump import pump_wanted
from custom_components.underfloor_heating.stats import DayStats, accumulate

T = 1_000_000.0
CLOSED = {n: "closed" for n in range(1, 7)}


def test_pump_starts_after_delay_and_stops_after():
    opening = {**CLOSED, 2: "opening"}
    assert pump_wanted(opening, T, None, T + 179, 180, 180, False) is False
    assert pump_wanted({**CLOSED, 2: "open"}, T, None, T + 180, 180, 180, False) is True
    assert pump_wanted({**CLOSED, 2: "closing"}, T, None, T + 900, 180, 180, False) is True
    u = T + 1000
    assert pump_wanted(CLOSED, None, u, u + 179, 180, 180, False) is True
    assert pump_wanted(CLOSED, None, u, u + 180, 180, 180, False) is False
    assert pump_wanted(CLOSED, None, None, u, 180, 180, True) is True


def test_flow_interpolates():
    loop = Loop(1, "Loop 1", "switch.x", flow_alone=1.2, flow_all=0.9)
    assert loop_flow(loop, 1) == 1.2
    assert loop_flow(loop, 6) == 0.9
    assert round(loop_flow(loop, 2), 2) == 1.14
    assert loop_flow(Loop(1, "Loop 1", "switch.x"), 3) is None
    assert loop_flow(Loop(1, "Loop 1", "switch.x", flow_alone=1.0), 3) == 1.0


def test_heat_kw():
    assert round(heat_kw({1: 2.0, 2: 2.0}, 38.4, 31.9), 2) == 1.81
    assert heat_kw({1: 2.0}, None, 31.9) is None
    assert heat_kw({}, 38.4, 31.9) == 0


def test_shares_sum_to_100():
    s = shares({1: 1.1, 2: 1.2, 5: 1.3})
    assert sum(s.values()) == 100 and s[5] > s[1]
    assert shares({}) == {}


def test_accumulate():
    day = DayStats("2026-11-28", {}, 0.0, None)
    day = accumulate(day, 60, {1, 2}, True, 1.8)
    day = accumulate(day, 60, {1}, False, None)
    assert day.open_min == {1: 2.0, 2: 1.0}
    assert day.pump_min == 1.0
    assert round(day.kwh, 3) == 0.03
