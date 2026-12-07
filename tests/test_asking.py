"""Adaptive: the rules the Settings page spells out, on the floor water alone.

0.7.0: a good value is remembered for each number of open loops and used at once when that
number changes; a step down needs `down_checks` checks above the band in a row; the
valve-limit test and the "try lower" step are gone (they walked the ask down, 6–7 Dec 2026).
"""

from dataclasses import replace

from custom_components.underfloor_heating.asking import (
    KNOB_S,
    SETTLE_S,
    Adaptive,
    AdState,
    check,
    closed,
    count,
    hot_water_ended,
    loops_changed,
    opened,
    settings_changed,
)

A = Adaptive(want=29, close=0.5, start=40, low=35, high=45, step=2, check_s=1200, down_checks=2)
T0 = 1_000_000.0
TWO = (5, 6)
FOUR = (2, 3, 5, 6)


def run(st: AdState, supply: float, minutes: float, t: float, a: Adaptive = A) -> tuple[AdState, float]:
    """The floor water held at `supply` for `minutes`, counted each minute, checked each minute."""
    for _ in range(int(minutes)):
        st = count(st, supply, True, t, t + 60)
        t += 60
        st = check(st, a, t)
    return st, t


def started(loops=TWO, st: AdState | None = None, a: Adaptive = A) -> tuple[AdState, float]:
    return opened(st or AdState(), a, T0, "Loop 6 opened", loops), T0


def test_starts_at_start_when_the_first_loop_opens():
    st, _ = started()
    assert st.flow == 40 and st.phase == "settling"
    assert st.steps[-1].kind == "start"


def test_nothing_is_decided_before_a_full_check():
    st, t = started()
    st, t = run(st, 27.0, 19, t)
    assert st.flow == 40


def test_below_the_band_steps_up_each_check():
    st, t = started()
    st, t = run(st, 27.6, 25, t)  # 5 min settling + 20 counted
    assert st.flow == 42 and st.phase == "rising"
    assert st.steps[-1].kind == "up" and "27.6" in st.steps[-1].why
    st, t = run(st, 27.7, 25, t)  # a small gain is no reason to stop: no valve-limit test
    assert st.flow == 44


def test_steps_up_stop_at_the_most_it_may_ask():
    st, t = started()
    for supply in (26.0, 26.6, 27.2, 27.8):
        st, t = run(st, supply, 25, t)
    assert st.flow == 45  # 40, 42, 44, then the last 1 °C to the ceiling
    st, t = run(st, 28.0, 25, t)
    assert st.flow == 45 and st.phase == "ceiling"
    assert [s.kind for s in st.steps].count("ceiling") == 1


def test_inside_the_band_holds_and_remembers_for_this_many_loops():
    st, t = started()
    st, t = run(st, 29.0, 25, t)
    assert st.flow == 40 and st.phase == "holding" and st.steps[-1].kind == "hold"
    assert st.memory == {"2": 40}


def test_holding_never_tries_lower():
    st, t = started()
    st, t = run(st, 29.2, 300, t)  # 5 h inside the band
    assert st.flow == 40 and [s.kind for s in st.steps].count("down") == 0


def test_one_check_above_does_not_step_down():
    st, t = started()
    st, t = run(st, 30.0, 25, t)
    assert st.flow == 40 and st.above == 1
    assert st.steps[-1].kind == "start"


def test_two_checks_above_step_down():
    st, t = started()
    st, t = run(st, 30.0, 45, t)
    assert st.flow == 38 and st.above == 0
    assert st.steps[-1].kind == "down" and "30.0" in st.steps[-1].why


def test_down_checks_is_the_setting():
    slow = replace(A, down_checks=4)
    st, t = started(a=slow)
    st, t = run(st, 30.0, 65, t, slow)
    assert st.flow == 40 and st.above == 3
    st, t = run(st, 30.0, 20, t, slow)
    assert st.flow == 38


def test_a_check_inside_the_band_resets_the_count_above():
    st, t = started()
    st, t = run(st, 30.0, 25, t)
    st, t = run(st, 29.0, 20, t)
    st, t = run(st, 30.0, 20, t)
    assert st.flow == 40 and st.above == 1


def test_a_step_down_never_goes_below_the_least_it_may_ask():
    st, t = started()
    st = replace(st, flow=36.0)
    st, t = run(st, 30.0, 45, t)
    assert st.flow == 35
    st, t = run(st, 30.0, 45, t)
    assert st.flow == 35 and st.phase == "lowest"


def test_going_to_more_loops_jumps_to_the_remembered_value():
    st, t = started()
    st = replace(st, memory={"2": 40, "4": 44})
    st = loops_changed(st, A, t, FOUR, "Loops 2, 3 opened")
    assert st.flow == 44 and st.steps[-1].kind == "remembered"
    assert "Loops 2, 3 opened" in st.steps[-1].why and "44" in st.steps[-1].why
    st = loops_changed(st, A, t + 600, TWO, "Loops 2, 3 closed")
    assert st.flow == 40


def test_a_count_with_nothing_remembered_keeps_the_flow():
    st, t = started()
    st = replace(st, memory={"2": 40})
    st = loops_changed(st, A, t, (3, 5, 6))
    assert st.flow == 40 and st.steps[-1].kind == "start"


def test_a_change_of_loops_resets_the_count_above_and_settles():
    st, t = started()
    st, t = run(st, 30.0, 25, t)
    st = loops_changed(st, A, t, FOUR)
    assert st.above == 0 and st.calm_from == t + SETTLE_S


def test_a_remembered_value_outside_the_limits_is_clamped():
    st, t = started()
    st = replace(st, memory={"4": 50})
    st = loops_changed(st, A, t, FOUR)
    assert st.flow == 45


def test_the_memory_survives_all_loops_closing():
    st, t = started()
    st, t = run(st, 29.0, 25, t)
    st = replace(closed(st), memory={"2": 42})
    assert st.flow is None and st.phase == "idle" and st.memory == {"2": 42}
    st, _ = started(st=st)
    assert st.flow == 42 and st.steps[-1].kind == "remembered"


def test_at_the_ceiling_below_the_band_for_an_hour_says_turn_the_knob():
    st, t = started()
    st = replace(st, flow=45.0)
    st, t = run(st, 27.0, 25, t)
    assert st.phase == "ceiling"
    st, t = run(st, 27.0, KNOB_S / 60, t)
    assert st.phase == "knob" and st.steps[-1].kind == "knob" and "knob" in st.steps[-1].why
    st, t = run(st, 27.0, 60, t)
    assert [s.kind for s in st.steps].count("knob") == 1


def test_back_inside_the_band_clears_the_knob_warning():
    st, t = started()
    st = replace(st, flow=45.0)
    st, t = run(st, 27.0, 90, t)
    assert st.phase == "knob"
    st, t = run(st, 29.0, 40, t)  # a whole window at 29.0
    assert st.phase == "holding" and st.short_since is None
    assert st.steps[-1].kind == "hold"


def test_hot_water_ended_starts_a_settle():
    st, t = started()
    st = hot_water_ended(st, t + 3000)
    assert st.calm_from == t + 3000 + SETTLE_S


def test_time_that_does_not_count_makes_the_check_wait():
    st, t = started()
    for _ in range(40):
        st = count(st, 27.0, False, t, t + 60)  # loops shut, pump off, or hot water for the taps
        t += 60
        st = check(st, A, t)
    assert st.flow == 40


def test_settling_after_a_change_is_not_counted():
    st, t = started()
    st = count(st, 20.0, True, t, t + SETTLE_S)  # the first 5 min after opening
    assert st.secs == 0


def test_state_survives_a_restart():
    st, t = started()
    st, t = run(st, 29.0, 25, t)
    again = AdState.from_dict(st.to_dict())
    assert again == st
    assert AdState.from_dict({"flow": 40, "junk": 1, "steps": [{"bad": 1}]}).flow == 40
    assert AdState.from_dict(None) == AdState()


def test_an_old_valve_limit_state_loads_as_holding():
    old = AdState.from_dict({"flow": 42, "phase": "valve_limit", "blocked_until": 1.0, "before": 28.1,
                             "stepped": "up", "limit_at": 27.7, "held_since": 5.0})
    assert old.flow == 42 and old.phase == "holding"
    assert AdState.from_dict({"flow": None, "phase": "lower"}).phase == "idle"
    assert AdState.from_dict({"flow": 40, "memory": {"2": 40, "x": "bad"}}).memory == {"2": 40}


def test_a_new_floor_water_wanted_forgets_the_remembered_values():
    st, t = started()
    st, t = run(st, 29.0, 25, t)
    assert st.memory == {"2": 40}
    assert settings_changed(st, replace(A, high=50)).memory == {"2": 40}
    assert settings_changed(st, replace(A, want=30)).memory == {}


def test_a_jump_to_a_remembered_value_is_not_judged_on_the_old_value_s_floor_water():
    """Review: 2 loops at 40, floor water 28.0; at minute 17 a third opens and 44 is asked.
    The check at minute 20 must not step up to 46 on minutes measured at 40."""
    st, t = started()
    st = replace(st, memory={"3": 44})
    st, t = run(st, 28.0, 17, t)
    st = loops_changed(st, A, t, (3, 5, 6))
    assert st.flow == 44
    st, t = run(st, 28.0, 3, t)
    assert st.flow == 44 and st.memory == {"3": 44}


def test_a_change_in_the_number_of_open_loops_starts_a_fresh_window():
    st, t = started()
    st, t = run(st, 29.0, 15, t)
    st = loops_changed(st, A, t, (3, 5, 6))
    assert st.secs == 0 and st.sum == 0 and st.last_check == t


def test_floor_water_above_the_band_clears_the_knob_warning():
    st, t = started()
    st = replace(st, flow=45.0, phase="knob", short_since=t - KNOB_S, calm_from=t, last_check=t, sum=0.0, secs=0.0)
    st, t = run(st, 30.0, 20, t)  # one whole check above: fewer than Step down after
    assert st.flow == 45 and st.above == 1
    assert st.phase == "holding"
