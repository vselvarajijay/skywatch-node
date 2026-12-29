"""Five faults on throwaway copies of the board. Each must break a check that passes today."""

import json
import os
from pathlib import Path

import pytest
from rfaudit import coexist, freqplan, layout_rules

FOLDER = Path(os.environ.get("AUDIT_WORK", "build/audit")) / "faults"


def fault(name):
    path = FOLDER / f"{name}.json"
    if not path.exists():
        pytest.fail("Run `make audit-faults` first. It makes the broken copies.")
    return json.loads(path.read_text())


def checks(data, limits, model):
    results = layout_rules.check(data, limits) + freqplan.check(freqplan.sources(data))
    results += coexist.Model(data, model, limits).run()
    return {r.id: r for r in results}


@pytest.fixture(scope="session")
def good(geometry, limits, model):
    return checks(geometry, limits, model)


def test_wrong_rf_trace_width(good, limits, model):
    bad = checks(fault("wide_trace"), limits, model)
    assert good["layout/impedance/ANT"].status == "PASS"
    assert bad["layout/impedance/ANT"].status == "FAIL"


def test_kicad_enforces_the_rf_rules():
    found = fault("rf-rules")
    assert any("RF feed width" in text for text in found), found


def test_split_ground_under_a_feed(good, limits, model):
    bad = checks(fault("split_ground"), limits, model)
    assert good["layout/reference/ANT"].status == "PASS"
    assert bad["layout/reference/ANT"].status == "FAIL"


def test_removed_filter(good, limits, model):
    bad = checks(fault("removed_filter"), limits, model)
    assert good["coexistence/filter/FL2"].status == "PASS"
    assert bad["coexistence/filter/FL2"].status == "FAIL"
    # Without the filter its best-case rejection is gone from the module's input level too.
    key = "coexistence/max safe input/phone_link/adsb_1090_module"
    assert bad[key].data["best_margin"] < good[key].data["best_margin"] - 20


def test_antennas_moved_closer(good, geometry, limits, model):
    data = fault("antennas_closer")
    bad = checks(data, limits, model)
    assert good["layout/antenna-pitch"].status == "PASS"
    assert bad["layout/antenna-pitch"].status == "FAIL"
    # Cached antenna coupling must stop counting.
    before, after = (layout_rules.structure_hash(d, "antennas") for d in (geometry, data))
    assert before != after


def test_clock_harmonic_in_a_receive_band(good, limits, model):
    bad = checks(fault("clock_harmonic"), limits, model)
    for key in (
        "frequency/crystal_27mhz/adsb_1090",
        "coexistence/in-band noise/crystal_27mhz/adsb_1090",
    ):
        assert key not in good and key in bad
    assert bad[key].status in ("UNPROVEN", "FAIL")
