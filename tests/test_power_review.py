from dataclasses import replace
from math import e

import power_review as model
import pytest
from parts import load_design

_, PARTS = load_design()


def test_real_supply_and_cc_paths():
    model.check_topology(PARTS)
    for ref in ("R31", "R32"):
        assert model.number(PARTS[ref].value) == 5100
    for ref in ("R91", "R92"):
        assert model.number(PARTS[ref].value) == 10000


@pytest.mark.parametrize("ref", ["U43", "R7", "R92", "FB5", "U24", "U40"])
def test_connections_fail_closed(ref):
    with pytest.raises(ValueError, match=ref):
        model.check_topology(PARTS | {ref: replace(PARTS[ref], pins={})})


def test_reference_corners_and_adverse_drift():
    nominal = model.rail_limits(PARTS)
    hot = model.rail_limits(PARTS, 60)
    assert nominal.minimum == pytest.approx(0.588 * (1 + 219780 / 51051))
    assert nominal.maximum == pytest.approx(0.612 * (1 + 220220 / 50949))
    assert hot.minimum < nominal.minimum < nominal.maximum < hot.maximum
    assert hot == model.rail_limits(PARTS, -60)
    assert min(hot.margins_mv) > 0
    assert nominal.margins_mv[1] < 50


def test_local_and_remote_caps_are_distinct():
    assert model.caps_uf(PARTS, "+5V", "5V_R") == pytest.approx(8.9)
    assert model.caps_uf(PARTS, "3V3_R") == pytest.approx(1.1)
    assert model.caps_uf(PARTS, "3V3_AMP") == pytest.approx(2.001)
    assert model.caps_uf(PARTS, "+3V3", "3V3_A") == pytest.approx(52.301)
    assert model.caps_uf(PARTS, "3V3_R", "3V3_LNA", "3V3_MIX", "3V3_CLK") == pytest.approx(13.401)


def test_current_and_charge_of_omitted_usb_branch():
    assert model.branch(PARTS, 5, 0) == pytest.approx((5000 / 47, 0))
    assert model.branch(PARTS, 5, 0.47) == pytest.approx((5000 / 47 / e, 50 * (1 - 1 / e)))
    assert model.branch(PARTS, 5, 100) == pytest.approx((0, 50))
    with pytest.raises(ValueError):
        model.branch(PARTS, 5, -1)
