"""Power calculations and hypothetical permission logic. No hardware measurements."""

from dataclasses import replace
from itertools import product

import pytest
import startup_options as model
from parts import load_design

_, PARTS = load_design()


def test_fitted_bias_and_cc_guards():
    model.check_board(PARTS)
    for ref in ("U6", "R7", "C121", "L11", "R31"):
        with pytest.raises(ValueError):
            model.check_board(PARTS | {ref: replace(PARTS[ref], fitted=False)})


def test_hardware_permission_truth_table():
    for flags in product((False, True), repeat=5):
        sink_n, rp3_n, valid_voltage, delay_elapsed, tripped = flags
        enabled = model.gate(
            sink_n=sink_n,
            rp3_n=rp3_n,
            valid_voltage=valid_voltage,
            delay_elapsed=delay_elapsed,
            tripped=tripped,
        )
        assert enabled == (flags == (False, False, True, True, False))


def test_current_reduction_timing():
    assert model.time_left_ms(None, 1, 1, 5) is None
    assert model.time_left_ms(20, 1, 1, 5) == 33
    assert model.time_left_ms(20, 1, 1, 38) == 0
    assert model.time_left_ms(20, 1, 1, 39) == -1
    for invalid in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            model.time_left_ms(20, 1, 1, invalid)


def test_voltage_window():
    uv = model.thresholds(100000, 10000, model.UV_TRIP, 25e-9)
    ov = model.thresholds(34400, 10000, model.OVLO, 100e-9)
    assert uv == pytest.approx((4.378, 4.533), abs=0.0005)
    assert ov == pytest.approx((5.241, 5.442), abs=0.0005)
    assert uv[1] < 5.0 < ov[0] < ov[1] < 5.5


def test_linear_ramp_limits():
    fast, branch = model.ramp_ma(PARTS, 5, 1e8)
    assert fast == pytest.approx(8.9e8)
    assert branch == pytest.approx(1000 * 5 / 47)
    assert model.ramp_ma(PARTS, 5, 0.1) == pytest.approx((0.89, 1.0))
    assert model.ramp_ma(PARTS, 5, 2) == pytest.approx((17.8, 19.90), abs=0.005)
    with pytest.raises(ValueError):
        model.ramp_ma(PARTS, 5, 0)


def test_bias_tangent():
    assert model.bias_ma(PARTS, 3.5 + 94 * 0.016) == pytest.approx(16)
    assert model.bias_ma(PARTS, 4.75) == pytest.approx(13.39, abs=0.005)


def test_power_conservation():
    for resistance in (0, 0.045):
        case = model.load(4.6, 3.2, 1.119, 0.5, 0.85, resistance)
        switch_w = case.input_a**2 * resistance
        output_w = 3.2 * 1.119 + 0.5 * case.protected_v
        assert case.input_a * 4.6 == pytest.approx(switch_w + output_w + case.converter_loss_w)
    for efficiency in (0, -0.1, 1.1):
        with pytest.raises(ValueError):
            model.load(4.6, 3.2, 1.119, 0.5, efficiency)
    with pytest.raises(ValueError):
        model.load(4.6, 3.2, 1.119, 0.5, 0.85, switch_r=1.5)


def test_release_sensitivity():
    assert model.charge_time_us(22, 35, 1) == pytest.approx(0.77)
    assert model.charge_time_us(22, 35, 0.5) == pytest.approx(1.54)
    with pytest.raises(ValueError):
        model.charge_time_us(22, 35, 0)
