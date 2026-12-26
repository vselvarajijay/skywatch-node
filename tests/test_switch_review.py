from dataclasses import replace
from itertools import product
from math import exp

import pytest
import switch_review as model
from parts import load_design
from power_review import rail_limits

_, PARTS = load_design()
CASES = model.options(PARTS)


@pytest.mark.parametrize(
    ("ref", "pin"),
    [("U40", "8"), ("U9", "4"), ("U10", "6"), ("R25", "1"), ("R26", "1"), ("C36", "2")],
)
def test_changed_control_or_supply_rejected(ref, pin):
    device = PARTS[ref]
    changed = replace(device, pins=device.pins | {pin: None})
    with pytest.raises(ValueError, match=ref):
        model.options(PARTS | {ref: changed})


def test_added_shunt_requires_model_update():
    extra = replace(PARTS["R26"], ref="Rextra", pins={"1": "SW_VDD", "2": "GND"})
    with pytest.raises(ValueError, match="Rextra"):
        model.options(PARTS | {"Rextra": extra})


def test_no_minimum_switch_current_cannot_bound_high_rail():
    baseline = CASES["Rev D"]
    assert baseline.series == 4700
    assert baseline.supply(3.366, 2 * 9e-6) == pytest.approx(3.2814)
    assert baseline.corners().maximum == pytest.approx(3.366)
    assert baseline.corners().minimum == pytest.approx(3.234 - 4747 * 40e-6)


@pytest.mark.parametrize("bias", CASES.values())
def test_analytic_bounds_match_all_dc_corners(bias):
    # Independently apply nodal current balance to SW_VDD.
    corners = []
    for u3, load, r, b in product((3.234, 3.366), (0, 40e-6), (0.99, 1.01), (0.99, 1.01)):
        g = 1 / (bias.series * r)
        corners.append((u3 * g - load) / (g + 1 / (bias.shunt * b)))
    assert bias.corners().maximum == pytest.approx(max(corners))
    assert bias.corners().minimum == pytest.approx(min(corners))


def test_rail_headroom_alone_can_miss_input_stress():
    digital = rail_limits(PARTS)
    rail, ctrl, high, low = model.margins_mv(CASES["Add 150k"].corners(), digital)
    assert rail > 0 and ctrl < 0 < high < low
    assert min(model.margins_mv(CASES["2.2k / 56k"].corners(), digital)) > 58


def test_decay_extremum_and_limits():
    # With equal amplitudes and a 2:1 time constant ratio the peak is V0/4.
    assert model.decay_peak(3, 3, 2, 1) == pytest.approx(0.75)
    assert model.decay_peak(3, 3, 1, 2) == 0
    assert model.decay_peak(3, 2.9, 1, 1) == pytest.approx(0.1)


def test_ideal_supply_loss_can_expose_a_static_candidate():
    held, peak = model.shutdown(PARTS, CASES["Rev D"])
    assert 3.3 * exp(-held / 470) == pytest.approx(0.6 * (1 + 220 / 51) - 0.3)
    assert peak == 0
    short, peak = model.shutdown(PARTS, CASES["1k / 27k"])
    assert short < 10
    assert peak == pytest.approx(0.839, abs=0.001)
    held, peak = model.shutdown(PARTS, CASES["2.2k / 56k"])
    assert held == pytest.approx(20.1, abs=0.05)
    assert peak < 0.02
