"""Synthetic scoring checks. No receiver measurement is implied."""

from io import StringIO

import pytest
from reception_score import score, wilson


def fixture(events, n=3, kind="rid", run=None):
    if run is None:
        run = "".join(f"abc,{i}\n" for i in range(n))
    return score(
        StringIO("run,trial\n" + run), StringIO("run,trial,latency_us\n" + events), kind, n
    )


def test_missing_and_late_trials_stay_in_denominator():
    report = fixture("abc,0,5000001\nabc,1,5000000\nabc,0,7000000\n")
    assert (report["missing"], report["late"], report["success"]) == (1, 1, 1)
    assert report["fraction"] == pytest.approx(1 / 3)
    assert report["p95_us"] is None
    assert report["p50_us"] == 5000001


def test_wilson_vs_known_reference_and_empty_capture():
    assert wilson(90, 100) == pytest.approx((0.82563434, 0.94477086))
    report = fixture("", 100, "uat")
    assert report["missing"] == 100
    assert report["probability_only"]["0.9"] == "misses"


def test_no_double_count_or_drop_on_out_of_order_rows():
    report = fixture("abc,1,20\nabc,1,10\nabc,0,30\nabc,2,25\n")
    assert report["p50_us"] == 25 and report["repeat_records"] == 1
    assert report["success"] == 3
    assert report["probability_only"]["0.95"] == "inconclusive"


def test_90_and_95_are_distinct_and_do_not_imply_system_acceptance():
    report = fixture("".join(f"abc,{i},10\n" for i in range(970)), 1000, "mode-s")
    assert report["probability_only"] == {"0.9": "meets", "0.95": "meets"}
    report = fixture("".join(f"abc,{i},10\n" for i in range(945)), 1000, "mode-s")
    assert report["probability_only"] == {"0.9": "meets", "0.95": "inconclusive"}


@pytest.mark.parametrize(
    "line", ["other,0,1", "abc,5,1", "abc,1,-1", "abc,0,1.2", "abc,0,", "abc,0,1,2"]
)
def test_inconsistent_trace_is_rejected(line):
    with pytest.raises(ValueError):
        fixture(line + "\n")


@pytest.mark.parametrize("run", ["abc,0\nabc,1\n", "abc,0\nabc,1\nabc,1\n", "abc,0\nx,1\nabc,2\n"])
def test_invalid_denominator(run):
    with pytest.raises(ValueError):
        fixture("", run=run)
