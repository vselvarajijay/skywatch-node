"""Checks of conditional T14 fixture bounds. No hardware data."""

from math import exp

import pytest
import switch_options as fixture


@pytest.mark.parametrize("sink", [None, 0.0, fixture.SINK_MAX])
@pytest.mark.parametrize("injected", [-fixture.LEAK, fixture.LEAK])
def test_fixture_kirchhoff(sink, injected):
    r = fixture.Network()
    rail, ctrl, drawn, sink_current = r.solve(3.3, fixture.PAIR_LOAD, injected, sink)
    assert 3.3 - rail == pytest.approx(r.feed * drawn)
    assert drawn == pytest.approx(rail / r.shunt + fixture.PAIR_LOAD + (rail - ctrl) / r.pull)
    assert (rail - ctrl) / r.pull + injected == pytest.approx(ctrl / r.bleed + sink_current)
    if sink is None:
        assert sink_current == 0
    else:
        assert ctrl - sink == pytest.approx(r.series * sink_current)


@pytest.mark.parametrize("released", [True, False])
def test_dc_corners_in_both_states(released):
    rows = list(fixture.corners(released))
    assert len(rows) == (256 if released else 512)
    for rail, ctrl, drawn, sink_current in rows:
        assert 1.8 < rail < 3.3
        assert 0 < ctrl < rail
        assert 0 < drawn < 2.54e-3
        if released:
            assert ctrl - 0.7 * rail > 0.499
            assert sink_current == 0
        else:
            assert 0.3 * rail - ctrl > 0.100
            assert 0 < sink_current < 1.24e-3


@pytest.mark.parametrize(
    "fall,cap,expected", [(5e4, 1e-9, 0.1928), (2e5, 1e-9, 0.4682), (5e4, 1e-8, 0.9842)]
)
def test_nslope_against_ngspice_maximum(fall, cap, expected):
    # Start at DC bias. The high-impedance output follows a one-pole ramp through Rup || Rd.
    # CTRL - VDD increases to the end of a monotone fall, then decays to the leakage offset.
    resistance = 1 / (1 / 2222 + 1 / 22220)
    tau = resistance * cap
    duration = 3.3 / fall
    offset = resistance * fixture.LEAK
    peak = offset + (10 / 11) * tau * fall * (1 - exp(-duration / tau))
    assert peak == pytest.approx(expected, abs=0.0001)
    upper, lower = fixture.Network().track(fall, cap)
    assert peak < upper
    assert offset == pytest.approx(lower)
    assert (upper < 0.3) == (peak < 0.3)


def test_envelope_requires_capacitance_slew_and_leakage_limits():
    net = fixture.Network()
    assert net.discharge_budget() == pytest.approx(16.77e-3, abs=5e-6)
    assert net.track() == pytest.approx((0.202, 0.101))
    assert net.track(leakage=150e-6)[1] > 0.3
    with pytest.raises(ValueError):
        net.track(fall=-1)
