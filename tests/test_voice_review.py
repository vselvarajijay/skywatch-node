"""Compare Python models to independent ngspice AC results from KiCad 9.0.9."""

from dataclasses import replace
from math import inf

import pytest
from parts import load_design
from voice_review import corners, final_match, lo_pad, split_db, values

_, PARTS = load_design()
V = values(PARTS)


def test_model_rejects_changed_node_or_extra_loading():
    wrong = replace(PARTS["C25"], pins={"1": "IF2", "2": "AMI"})
    with pytest.raises(ValueError, match="C25"):
        values(PARTS | {"C25": wrong})
    with pytest.raises(ValueError, match="Cextra"):
        values(PARTS | {"Cextra": PARTS["C24"]})
    with pytest.raises(ValueError, match="U5"):
        values(PARTS | {"U5": replace(PARTS["U5"], mpn="different mixer")})


def test_both_inductor_suffixes_and_all_endpoint_combinations():
    cases = list(corners(V, ("L12", "L13", "C24", "R13", "C25")))
    assert len({tuple(c.values()) for c in cases}) == 32
    for ref, width in (("L12", 0.05), ("L13", 0.10)):
        factors = [c[ref] / V[ref] for c in cases]
        assert (min(factors), max(factors)) == pytest.approx((1 - width, 1 + width))


def test_mixer_matches_two_terminated_branches_with_common_source():
    # AC 1 across the tied U5 pins. Compare 50 ohm loads at BPF2_OUT and IF1.
    assert [split_db(V, f) for f in (21.4, 118, 127.5, 137)] == pytest.approx(
        [-12.902942, 13.818114, 27.823995, 14.445406], abs=1e-5
    )


def test_oscillator_feed_matches_ac_sweep_with_50_ohm_source_and_load():
    assert [lo_pad(V, f)[1] for f in (139.4, 150, 158.4)] == pytest.approx(
        [6.154282, 6.154093, 6.153969], abs=1e-5
    )


@pytest.mark.parametrize(
    "added_pf, resistance, impedance, deficit",
    [
        (0, inf, 73.05066 - 46.98563j, 1.523615),
        (1, 7000, 78.98814 - 30.92261j, 2.004400),
        (5, inf, 53.36267 + 0.44268j, 0.999039),
    ],
)
def test_ami_matches_21mhz_ac_solution(added_pf, resistance, impedance, deficit):
    # 1 V open circuit, 50 ohm source. Zin from IF2, voltage ratio from AMI.
    zin, loss = final_match(V, extra_pf=added_pf, ami_ohm=resistance)
    assert zin == pytest.approx(impedance, abs=1e-4)
    assert loss == pytest.approx(deficit, abs=1e-5)
