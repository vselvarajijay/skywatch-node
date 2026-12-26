from dataclasses import replace

import cc_review as cc
import pytest
from parts import load_design

_, PARTS = load_design()


def test_both_paths_and_unexpected_shunt():
    cc.check_sense_paths(PARTS)
    for ref in ("R31", "R32", "R91", "R92", "U40", "J1"):
        with pytest.raises(ValueError):
            cc.check_sense_paths(PARTS | {ref: replace(PARTS[ref], fitted=False)})
    cap = replace(PARTS["C120"], pins={"1": "CC2_SENSE", "2": "GND"})
    with pytest.raises(ValueError, match="CC2"):
        cc.check_sense_paths(PARTS | {"C120": cap})
    with pytest.raises(ValueError, match="R91"):
        cc.check_sense_paths(PARTS | {"R91": replace(PARTS["R91"], value="1k")})


def test_type_c_25_table_4_36_example():
    # Published ±10% Rd example, including the cable offset for resistive sources.
    expected = [(0.277, 0.612), (0.746, 1.164), (1.369, 2.042)]
    for source, limits in zip(cc.SOURCES, expected):
        assert cc.dc_window(source, (4590, 5610)) == pytest.approx(limits, abs=0.0005)


def test_ideal_power_up_low_can_change_termination():
    low, high = cc.power_up_case((5049, 5151), (9900, 10100))
    assert low == pytest.approx(5049 * 9900 / (5049 + 9900))
    assert low < high < 5100 * 0.8


def test_sensitivity_case_and_current_source_bounds():
    bands = [cc.dc_window(s, (5049, 5151), 10100, cc.PIN_CURRENT) for s in cc.SOURCES]
    for band, source in zip(bands, cc.SOURCES):
        ideal = cc.dc_window(source, (5049, 5151))
        assert band[0] < ideal[0] < ideal[1] < band[1] < 2.9
        for current in cc.extremes(source.current_ua, source.current_tolerance):
            assert band[0] <= current * 1e-6 * 5100 <= band[1]
    gaps = [(hi[0] - lo[1]) / 2 - cc.ADC_ERROR for lo, hi in zip(bands, bands[1:])]
    assert gaps == pytest.approx((0.0693, 0.1351), abs=0.0001)


@pytest.mark.parametrize("tol", [0.10, 0.20])
def test_unpowered_linear_shunt_limit(tol):
    shunt = cc.min_pad_resistance(5049, 9900, tol)
    assert 1 / (1 / 5049 + 1 / (9900 + shunt)) == pytest.approx(5100 * (1 - tol))
    with pytest.raises(ValueError):
        cc.min_pad_resistance(4080, 9900, tol)
