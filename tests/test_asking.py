"""How warm the floor asks the boiler to be, worked out from what already happened."""

from custom_components.underfloor_heating.asking import Level, check_plan, decide, levels_from

H = 3600.0


def series(*pairs):
    return list(pairs)


def test_levels_average_supply_per_asked_temperature_while_a_loop_is_open():
    # 0–2 h asked 37, 2–4 h asked 40; a loop open throughout; supply steps with it.
    s = levels_from(
        asked=series((0, 37.0), (2 * H, 40.0)),
        supply=series((0, 27.0), (1 * H, 28.0), (2 * H, 29.0)),
        open_=series((0, True)),
        pump=None, start=0, end=4 * H, settle_s=0,
    )
    assert s == [Level(37, 27.5, 2.0), Level(40, 29.0, 2.0)]


def test_closed_loops_pump_off_and_settling_do_not_count():
    s = levels_from(
        asked=series((0, 42.0)),
        supply=series((0, 30.0), (1 * H, 20.0), (2 * H, 30.0)),
        open_=series((0, True), (1 * H, False), (2 * H, True)),  # idle hour: water cools, must not count
        pump=series((0, True), (3 * H, False)),  # pump off for the last hour: must not count
        start=0, end=4 * H, settle_s=600,
    )
    # counted: 0:10–1:00 and 2:10–3:00 (each loop opening settles 10 min)
    assert s == [Level(42, 30.0, round(100 / 60, 2))]


def test_asked_change_restarts_settling():
    s = levels_from(
        asked=series((0, 40.0), (1 * H, 44.0)),
        supply=series((0, 30.0)),
        open_=series((0, True)), pump=None, start=0, end=2 * H, settle_s=1800,
    )
    assert s == [Level(40, 30.0, 0.5), Level(44, 30.0, 0.5)]


def test_unknown_readings_are_skipped_and_data_before_start_is_ignored():
    s = levels_from(
        asked=series((-5 * H, 50.0), (0, 40.0)),
        supply=series((-5 * H, 99.0), (0, None), (1 * H, 31.0)),
        open_=series((-5 * H, True)), pump=None, start=0, end=2 * H, settle_s=0,
    )
    assert s == [Level(40, 31.0, 1.0)]


SAMPLE = [Level(40, 35.2, 3), Level(42, 36.4, 9), Level(44, 36.6, 4), Level(46, 36.7, 2.5)]


def test_lowest_temperature_within_half_a_degree_of_the_warmest():
    d = decide(SAMPLE, mixing=38, start=42, ceiling=55)
    assert (d.flow, d.state, d.chosen) == (42, "worked_out", 42)
    assert d.best == 36.7


def test_still_rising_at_the_top_asks_the_top():
    house = [Level(37, 27.3, 5.5), Level(40, 28.6, 8), Level(42, 29.1, 2)]
    d = decide(house, mixing=32, start=37, ceiling=55)
    assert (d.flow, d.state, d.chosen) == (42, "rising", 42)


def test_too_little_data_keeps_the_starting_point():
    d = decide([Level(42, 36.4, 9), Level(44, 36.6, 0.2)], mixing=38, start=42, ceiling=55)
    assert (d.flow, d.state, d.chosen) == (42, "collecting", None)
    assert decide([], mixing=38, start=42, ceiling=55).state == "collecting"


def test_valve_is_the_limit_when_the_warmest_water_stays_well_under_the_setting():
    d = decide([Level(40, 32.9, 3), Level(42, 33.5, 9), Level(44, 33.6, 4)], mixing=38, start=42, ceiling=55)
    assert (d.flow, d.state) == (42, "valve_limit")


def test_never_above_the_ceiling_nor_below_the_valve():
    d = decide([Level(54, 30.0, 2), Level(58, 34.0, 2)], mixing=38, start=42, ceiling=55)
    assert d.flow == 55
    d = decide([Level(30, 36.0, 2), Level(34, 36.1, 2)], mixing=38, start=42, ceiling=55)
    assert d.flow == 39


def test_check_plan_around_the_current_request():
    assert check_plan(42, mixing=38, ceiling=55) == [39, 40, 42, 44, 46]
    assert check_plan(40, mixing=38, ceiling=43) == [39, 40, 42, 43]


def test_recorder_states_become_series():
    from custom_components.underfloor_heating.asking import any_open, flags, numbers

    assert numbers([(0, "40"), (1, "unavailable")]) == [(0, 40.0), (1, None)]
    assert flags([(0, "on"), (1, "off"), (2, "unknown")]) == [(0, True), (1, False), (2, None)]
    one = [(0, "closed"), (10, "open"), (30, "closed")]
    two = [(0, "closed"), (20, "open"), (40, "closed")]
    assert any_open([one, two]) == [(0, False), (10, True), (40, False)]


def test_one_temperature_left_keeps_the_earlier_decision():
    # The floor asks 40 for days; the lower temperatures age out of the window.
    d = decide([Level(40, 29.0, 20)], mixing=32, start=37, ceiling=55, previous=40)
    assert (d.flow, d.state) == (40, "collecting")
    assert decide([Level(40, 29.0, 20)], mixing=32, start=37, ceiling=55).flow == 37


def test_rising_across_a_wide_gap_steps_up_two_degrees_at_a_time():
    # Radiators made the boiler run at 50; the floor alone ran at 40.
    d = decide([Level(40, 29.0, 20), Level(50, 30.0, 3)], mixing=32, start=37, ceiling=55)
    assert (d.flow, d.state) == (42, "rising")


def test_check_plan_never_below_the_valve_plus_one():
    from custom_components.underfloor_heating.asking import check_plan
    assert check_plan(34, mixing=32, ceiling=55) == [33, 34, 36, 38]
