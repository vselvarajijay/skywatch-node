"""Check the timing analysis against direct forward replay on a short cycle."""

from math import gcd

import pytest
from scan_review import firmware_schedule, opportunities


def test_requested_dwell_and_order():
    # If the scanner changes, revisit the documented Rev D comparison.
    assert firmware_schedule() == ((6, 149, 6, 44, 6, 1, 6, 11), 220)


@pytest.mark.parametrize("interval", [1, 3, 4, 7, 10, 20, 33])
@pytest.mark.parametrize("channel", [6, 44, 123])
def test_waits_match_replay(interval, channel):
    schedule = (6, 1, 6, 44)
    dwell, guard = 5, 1
    cycle = len(schedule) * dwell
    slots = cycle // gcd(cycle, interval)
    actual = opportunities(schedule, dwell, channel, interval, guard)
    for phase in range(cycle):
        expected = None
        for step in range(slots):
            slot, offset = divmod((phase + interval * step) % cycle, dwell)
            if schedule[slot] == channel and offset >= guard:
                expected = step * interval
                break
        assert actual.waits[phase] == expected


def test_one_second_events():
    order, dwell = firmware_schedule()
    for channel in [1, 11, 44, 149]:
        result = opportunities(order, dwell, channel, 1000)
        assert result.by(5000) == 0.75
        assert result.percentile(95) == 11000
        assert result.percentile(100) == 15000
    assert opportunities(order, dwell, 6, 1000).percentile(100) == 2000


def test_unreachable_phases_count_as_misses():
    order, dwell = firmware_schedule()
    rare = opportunities(order, dwell, 44, 880)
    assert rare.by(1000000) == 0.25
    assert rare.percentile(25) == 880
    assert rare.percentile(26) is None
    assert rare.percentile(95) is None
    assert opportunities(order, dwell, 6, 880).by(1000000) == 0.50
    equal = tuple(dict.fromkeys(order))
    assert opportunities(equal, dwell, 44, 880).percentile(100) == 3520
    assert opportunities(equal, dwell, 44, 550).by(1000000) == 0.4


def test_schedule_change_is_flagged(tmp_path):
    path = tmp_path / "main.cpp"
    path.write_text("constexpr uint32_t DWELL_MS = 99;")
    with pytest.raises(ValueError):
        firmware_schedule(path)
