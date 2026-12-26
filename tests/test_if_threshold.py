"""Independent algebra, reference plane and evidence checks for T04."""

from dataclasses import replace
from math import inf, log10, sqrt

import if_threshold as model
import pytest
import radio_budget as rb
from parts import load_design

_, PARTS = load_design()


def test_split_respects_if_pad_and_load():
    model.check_split(PARTS)
    with pytest.raises(ValueError, match="R10"):
        model.check_split(PARTS | {"R10": replace(PARTS["R10"], value="75R")})
    with pytest.raises(ValueError, match="IF2"):
        model.check_split(PARTS | {"TPextra": PARTS["TP4"]})
    with pytest.raises(ValueError, match="IF2 boundary"):
        model.Front.from_radio(replace(rb.TYPICAL, if_amplifier=None))


def test_matched_power_and_voltage_reference():
    assert model.dbm(model.TARGET_W) == pytest.approx(-106.9897)
    assert model.uv(model.TARGET_W) == pytest.approx(1)
    assert model.ami_uv(model.TARGET_W, 0) == pytest.approx(sqrt(30))
    assert model.dbm(model.IDEAL_W) == pytest.approx(-115.7361)
    assert model.Front(0, 0).limit(reserve_db=0) == pytest.approx(model.TARGET_W, abs=1e-25)


@pytest.mark.parametrize("radio,microvolts", [(rb.TYPICAL, 8.84025026), (rb.POOR, 0.51231734)])
def test_inverse_friis_and_forward_round_trip(radio, microvolts):
    front = model.Front.from_radio(radio)
    power = front.limit()
    assert model.uv(power) == pytest.approx(microvolts)
    f = 10 ** (front.nf_db / 10)
    g = 10 ** (front.gain_db / 10)
    # Combine the two noises in watts at the IF2 output of the upstream receiver.
    wanted = g * model.TARGET_W * 10**-0.1
    upstream = g * f * rb.THERMAL_NOISE * 3000
    added = (power / model.IDEAL_W - 1) * rb.THERMAL_NOISE * 3000
    assert 10 * log10(wanted * 0.3**2 / (2 * (upstream + added))) == pytest.approx(10)


def test_front_noise_can_consume_budget_before_u7():
    poor = model.Front.from_radio(rb.POOR)
    assert model.uv(poor.limit(0)) == pytest.approx(2.29561386)
    assert replace(poor, nf_db=poor.nf_db + 0.03).limit() is None
    assert replace(poor, gain_db=80, nf_db=poor.nf_db + 0.03).limit() is None


def test_u6_alternative_uses_real_pad_gain_and_noise():
    gain_db, nf_db = model.with_u6(rb.TYPICAL, 16).if_amplifier
    assert gain_db == pytest.approx(21.9244 - rb.pad_loss(150, 39))
    assert nf_db == pytest.approx(2.17562197)
    assert model.uv(model.Front.from_radio(model.with_u6(rb.POOR, 16)).limit()) == pytest.approx(
        0.95599871
    )
    with pytest.raises(ValueError):
        model.with_u6(rb.TYPICAL, 24)


def test_closed_intervals_and_model_floor():
    front = model.Front.from_radio(rb.TYPICAL)
    limits = tuple(f.limit() for f in front.corners(0.3, 0.2))
    assert limits[0] < front.limit() < limits[1]
    assert model.assess(limits, -89, 0.4) == "within allocation"
    assert model.assess(limits, -88, 0.4) == "inconclusive"
    assert model.assess(limits, -87, 0.4) == "misses allocation"
    assert model.assess((None, limits[1]), -89, 0.4) == "inconclusive"
    assert model.assess((None, None), -89, 0.4) == "misses allocation"
    assert model.assess(limits, -116, 0.1) == "check calibration and noise model"
    with pytest.raises(ValueError):
        model.Front(10, -0.1).limit()
    with pytest.raises(ValueError):
        model.Front(10, 3).corners(-0.2, 0)
    with pytest.raises(ValueError):
        model.assess(limits, -89, inf)
