"""The pump's timing, the heat estimate and the daily numbers."""

from custom_components.underfloor_heating.heat import heat_kw, loop_flow, shares
from custom_components.underfloor_heating.model import Settings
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


CAL = Settings(pump_speed=2, flow_one={"0": 0.3, "1": 1.2, "2": 1.9, "3": 2.4},
               flow_all={"0": 0.1, "1": 0.8, "2": 1.3, "3": 1.7})


def test_flow_interpolates_at_the_set_speed():
    assert loop_flow(CAL, 1, None) == 1.9
    assert loop_flow(CAL, 6, None) == 1.3
    assert round(loop_flow(CAL, 2, True), 2) == 1.78


def test_flow_follows_the_pump_speed_setting():
    from dataclasses import replace
    assert loop_flow(replace(CAL, pump_speed=3), 1, True) == 2.4


def test_flow_uses_the_pump_off_readings_while_the_plug_is_off():
    assert loop_flow(CAL, 1, False) == 0.3
    assert loop_flow(CAL, 6, False) == 0.1


def test_flow_unknown_without_a_reading_for_the_speed():
    assert loop_flow(Settings(), 3, None) is None
    assert loop_flow(Settings(flow_one={"2": 1.0}), 3, None) == 1.0
    assert loop_flow(Settings(pump_speed=3, flow_one={"2": 1.0}), 3, None) is None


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


def test_a_cleared_reading_counts_as_missing():
    from custom_components.underfloor_heating.model import calibrated
    s = Settings(pump_speed=2, flow_one={"2": None, "1": 1.2}, flow_all={"2": None})
    assert calibrated(s) is False
    assert loop_flow(s, 3, None) is None
