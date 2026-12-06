"""Adaptive: the five rules the Settings page spells out, on the floor water alone."""

from custom_components.underfloor_heating.asking import (
    SETTLE_S,
    Adaptive,
    AdState,
    check,
    closed,
    count,
    loops_changed,
    opened,
)

A = Adaptive(want=29, close=0.5, start=40, low=35, high=45, step=2, check_s=1200, lower_s=7200, gain=0.3)
T0 = 1_000_000.0


def run(st: AdState, supply: float, minutes: float, t: float) -> tuple[AdState, float]:
    """The floor water held at `supply` for `minutes`, counted each minute, checked each minute."""
    for _ in range(int(minutes)):
        st = count(st, supply, True, t, t + 60)
        t += 60
        st = check(st, A, t)
    return st, t


def started() -> tuple[AdState, float]:
    return opened(AdState(), A, T0, "Loop 6 opened"), T0


def test_rule1_starts_at_start_when_the_first_loop_opens():
    st, _ = started()
    assert st.flow == 40 and st.phase == "settling"
    assert st.steps[-1].kind == "start"


def test_nothing_is_decided_before_a_full_check():
    st, t = started()
    st, t = run(st, 27.0, 19, t)
    assert st.flow == 40


def test_rule2_steps_up_while_the_floor_water_is_short():
    st, t = started()
    st, t = run(st, 27.6, 25, t)  # 5 min settling + 20 counted
    assert st.flow == 42 and st.phase == "rising"
    assert st.steps[-1].kind == "up" and "27.6" in st.steps[-1].why


def test_rule3_a_step_that_did_not_help_is_taken_back_and_blocks_stepping_up():
    st, t = started()
    st, t = run(st, 27.6, 25, t)
    assert st.flow == 42
    st, t = run(st, 27.7, 25, t)  # +0.1: the valve is the limit
    assert st.flow == 40 and st.phase == "valve_limit"
    assert st.steps[-1].kind == "limit" and "mixing valve" in st.steps[-1].why
    limit_t = st.steps[-1].t
    st, t = run(st, 27.7, (limit_t + 2 * 20 * 60 - 60 - t) / 60, t)
    assert st.flow == 40 and st.phase == "valve_limit"  # blocked for two checks
    st, t = run(st, 27.7, 1, t)
    assert st.flow == 42  # tried again after two checks (40 min)
    st, t = run(st, 27.7, 25, t)
    kinds = [s.kind for s in st.steps]
    assert kinds.count("up") == 2 and kinds.count("limit") == 2  # tried again after two checks, and again no use
    assert st.flow == 40


def limited() -> tuple[AdState, float]:
    st, t = started()
    st, t = run(st, 27.6, 25, t)
    st, t = run(st, 27.7, 25, t)
    assert st.phase == "valve_limit" and st.limit_at == 27.7
    return st, t


def test_more_loops_opening_lifts_the_valve_limit_at_the_next_check():
    st, t = limited()
    st = loops_changed(st, t, (1, 2, 6), "Loops 1, 2 opened")
    assert st.phase == "changed" and st.blocked_until is None
    assert st.steps[-1].kind == "changed" and "Loops 1, 2 opened" in st.steps[-1].why
    st, t = run(st, 25.7, 20, t)
    assert st.flow == 42 and st.phase == "rising"


def test_floor_water_falling_well_below_the_valve_limit_lifts_it():
    st, t = limited()
    st, t = run(st, 26.9, 20, t)  # 0.8 below what the valve held
    assert st.flow == 42 and st.phase == "rising"
    assert "well below the 27.7" in st.steps[-1].why


def test_floor_water_near_the_valve_limit_keeps_it():
    st, t = limited()
    st, t = run(st, 27.4, 20, t)  # within close of what the valve held
    assert st.flow == 40 and st.phase == "valve_limit"


def test_loops_opening_after_a_step_up_do_not_count_against_that_step():
    st, t = started()
    st, t = run(st, 28.2, 25, t)
    assert st.flow == 42 and st.stepped == "up"
    st = loops_changed(st, t, (1, 2, 6))
    assert st.stepped is None and st.phase == "rising"  # no limit was in force: nothing logged
    st, t = run(st, 28.3, 20, t)  # cold loops held the floor water down; that is no valve limit
    assert st.phase != "valve_limit" and st.flow == 44


def test_rule2_keeps_stepping_while_each_step_helps_and_stops_at_the_ceiling():
    st, t = started()
    for supply in (26.0, 26.6, 27.2, 27.8):
        st, t = run(st, supply, 25, t)
    assert st.flow == 45  # 40, 42, 44, then the last 1 °C to the ceiling
    st, t = run(st, 28.0, 25, t)
    assert st.flow == 45 and st.phase == "ceiling"
    assert [s.kind for s in st.steps].count("ceiling") == 1


def test_rule4_holds_inside_the_band_then_tries_lower_and_keeps_it_if_it_holds():
    st, t = started()
    st, t = run(st, 29.2, 25, t)
    assert st.flow == 40 and st.phase == "holding" and st.steps[-1].kind == "hold"
    st, t = run(st, 29.2, 120, t)  # held 2 h
    assert st.flow == 38 and st.steps[-1].kind == "down"
    st, t = run(st, 29.0, 25, t)
    assert st.flow == 38 and st.phase == "holding"


def test_rule4_goes_back_up_when_the_lower_value_is_too_little():
    st, t = started()
    st, t = run(st, 29.2, 25, t)
    st, t = run(st, 29.2, 120, t)
    assert st.flow == 38
    st, t = run(st, 27.9, 25, t)
    assert st.flow == 40 and st.steps[-1].kind == "back"
    st, t = run(st, 29.0, 100, t)
    assert st.flow == 40  # holds another 2 h before trying again


def test_rule4_never_tries_below_the_lowest():
    st, t = started()
    st = AdState(**{**st.__dict__, "flow": 36.0})
    st, t = run(st, 29.0, 25, t)
    st, t = run(st, 29.0, 125, t)
    assert st.flow == 35  # one step would be 34: it stops at 35
    st, t = run(st, 29.0, 125, t)
    assert st.flow == 35


def test_rule5_steps_down_at_once_above_the_band():
    st, t = started()
    st, t = run(st, 30.4, 25, t)
    assert st.flow == 38 and st.steps[-1].kind == "down"


def test_time_that_does_not_count_makes_the_check_wait():
    st, t = started()
    for _ in range(40):
        st = count(st, 27.0, False, t, t + 60)  # loops shut or pump off
        t += 60
        st = check(st, A, t)
    assert st.flow == 40


def test_settling_after_a_change_is_not_counted():
    st, t = started()
    st = count(st, 20.0, True, t, t + SETTLE_S)  # the first 5 min after opening
    assert st.secs == 0


def test_closing_every_loop_forgets_the_asked_value():
    st, _ = started()
    st = closed(st)
    assert st.flow is None and st.phase == "idle"


def test_state_survives_a_restart():
    st, t = started()
    st, t = run(st, 27.6, 25, t)
    again = AdState.from_dict(st.to_dict())
    assert again == st
    assert AdState.from_dict({"flow": 40, "junk": 1, "steps": [{"bad": 1}]}).flow == 40
    assert AdState.from_dict(None) == AdState()
