"""Desktop checks for the aircraft models. RF performance still requires a prototype."""

from dataclasses import replace
from math import pi

import aircraft_review as rf
import pytest
from parts import load_design

_, PARTS = load_design()
VALUES = rf.components(PARTS)


def test_circuit_guards():
    with pytest.raises(ValueError, match="U24"):
        rf.components(PARTS | {"U24": replace(PARTS["U24"], mpn="different module")})
    with pytest.raises(ValueError, match="FL3"):
        rf.components(PARTS | {"FL3": replace(PARTS["FL3"], fitted=False)})
    with pytest.raises(ValueError, match="Unexpected load"):
        rf.components(PARTS | {"C999": replace(PARTS["C60"], ref="C999")})


def test_ideal_three_element_response():
    # Independent 50 ohm ABCD matrix for two equal series arms and a shunt inductor.
    f = 1030
    jw = 2j * pi * f * 1e6
    z = 1 / (jw * VALUES["C60"])
    y = 1 / (jw * VALUES["L20"])
    s21 = 2 / (2 * (1 + z * y) + (2 * z + z * z * y) / 50 + 50 * y)
    network = {"C60": z, "C61": z, "L20": 1 / y}
    actual = rf.input_loss(network, f, diode=0)
    assert actual == pytest.approx(rf.loss(s21 / 2))
    assert actual == pytest.approx(0.120504, abs=1e-6)


@pytest.mark.parametrize(
    "mhz,front,split",
    [(978, 0.405663, 3.164006), (1030, 0.234701, 3.172949), (1090, 0.150607, 3.244921)],
)
def test_lumped_models_against_ngspice_39(mhz, front, split):
    z = rf.impedance(VALUES, mhz)
    assert rf.input_loss(z, mhz) == pytest.approx(front, abs=1e-5)
    for branch in ("A", "B"):
        assert rf.split_loss(z, branch) == pytest.approx(split, abs=1e-5)
    lo, hi = rf.input_corners(VALUES, mhz)
    assert 0 < lo < front < hi


def test_isolation_resistor_only_affects_asymmetric_loads():
    z = rf.impedance(VALUES, 1090)
    altered = z | {"R101": 200}
    assert rf.split_loss(z, "A") == pytest.approx(rf.split_loss(altered, "A"))
    assert rf.split_loss(z, "A", 0.95) != pytest.approx(rf.split_loss(altered, "A", 0.95))


def test_cascade_and_compression_conventions():
    # In linear units F = F1 + (F2-1)/G1 + (F3-1)/(G1*G2).
    before, after = 2, 5
    amp = rf.amplifier(1090)
    b = rf.Budget(before, after, amp)
    gain1 = 10 ** (-before / 10)
    gain2 = 10 ** (amp.gain / 10)
    expected = (
        1 / gain1
        + (10 ** (amp.noise / 10) - 1) / gain1
        + (10 ** (after / 10) - 1) / (gain1 * gain2)
    )
    assert 10 ** (b.noise / 10) == pytest.approx(expected)
    assert amp.ip1 + amp.gain - 1 == pytest.approx(amp.op1)


@pytest.mark.parametrize("band", rf.BANDS)
def test_comparison_uses_passive_baseline_and_distinct_branches(band):
    options = rf.compare(VALUES, *band)
    passive, current, early = (options[k] for k in ("Passive", "Rev D", "SAW first"))
    assert passive.noise == pytest.approx(-passive.gain)
    assert early.pre == pytest.approx(passive.pre + band[2])
    assert current.noise < passive.noise < early.noise
    assert 0 - current.gain < current.pre + current.amp.ip1


def test_l20_tolerance_and_circuit_identity():
    inductance = VALUES["L20"]
    assert inductance * rf.tolerance("L20", inductance) == pytest.approx(0.2e-9, abs=1e-20)
    for ref in ("C60", "L20", "U47", "FL4"):
        with pytest.raises(ValueError, match=ref):
            rf.components(PARTS | {ref: replace(PARTS[ref], mpn="unreviewed")})


def test_3v3_data_and_interpolation():
    assert rf.amplifier(950) == rf.Amplifier(18.22, 0.68, 18.87)
    assert rf.amplifier(1000, -45).op1 == 19.57
    assert rf.amplifier(1200, 85).gain == pytest.approx(16.44)
    assert rf.amplifier(978).gain == pytest.approx(18.0352)
    assert rf.amplifier(1030).ip1 == pytest.approx(2.3425)
    for args in ((900,), (1201,), (1090, 20)):
        with pytest.raises(ValueError, match="No U46 data"):
            rf.amplifier(*args)


def test_1030_blocker_reference_planes():
    j3, fl2, fl3 = rf.compression(VALUES, 1030)
    assert j3 == pytest.approx(2.3425 + 0.234701 + 0.582667, abs=1e-5)
    assert fl2 == pytest.approx(19.048 - 3.172949, abs=1e-5)
    assert fl3 == pytest.approx(fl2)
    assert rf.compression(VALUES, 1030, 85)[0] < j3 < rf.compression(VALUES, 1030, -45)[0]


@pytest.mark.parametrize("band", rf.BANDS)
def test_gain_pad_noise_crossover(band):
    path = rf.compare(VALUES, *band)["Rev D"]
    thresholds = []
    for pad in (0, 3, 6, 9):
        thresholds.append(path.break_even(pad))
        module = 10 ** (thresholds[-1] / 10)
        # First combine the matched pad and module, then add them to the front end.
        total = 10 ** (path.noise / 10) + (module * 10 ** (pad / 10) - 1) / 10 ** (path.gain / 10)
        assert total == pytest.approx(module)
    assert thresholds == sorted(thresholds)
    assert path.break_even(12) is None
    with pytest.raises(ValueError, match="nonnegative"):
        path.break_even(-1)
