import pytest
from scan_experiment import TRIAL_MS, missed_periods, timeline
from scan_review import firmware_schedule, opportunities


def test_timeline_matches_original_including_guard():
    order, dwell = firmware_schedule()
    slots = timeline(order, (dwell,), 20)
    for channel in set(order):
        assert opportunities(slots, 1, channel, 880) == opportunities(
            order, dwell, channel, 880, 20
        )


def test_trial_preserves_visits_and_relative_channel_time():
    order, _ = firmware_schedule()
    slots = timeline(order, TRIAL_MS, 20)
    assert [c for i, c in enumerate(slots) if c and slots[i - 1] is None] == list(order) * 5
    for c in set(order):
        assert slots.count(c) == order.count(c) * (sum(TRIAL_MS) - 5 * 20)
    with pytest.raises(ValueError):
        timeline(order, TRIAL_MS, 140)


@pytest.mark.parametrize("guard", [0, 20])
def test_residue_screen_matches_phase_replay(guard):
    order, dwell = firmware_schedule()
    for sweeps in [(dwell,), TRIAL_MS]:
        slots = timeline(order, sweeps, guard)
        intervals = [220, 424, 440, 530, 848, 880, 1000]
        misses = missed_periods(slots, set(order), intervals)
        for period in intervals:
            worst = max(opportunities(slots, 1, c, period).waits.count(None) for c in set(order))
            assert misses.get(period, 0) == pytest.approx(worst / len(slots))


def test_trial_trades_fewer_permanent_misses_for_slower_one_second_events():
    order, dwell = firmware_schedule()
    base = timeline(order, (dwell,), 20)
    trial = timeline(order, TRIAL_MS, 20)
    periods = range(100, 1025)
    current = missed_periods(base, set(order), periods)
    candidate = missed_periods(trial, set(order), periods)
    assert max(candidate.values()) < max(current.values())
    assert 880 in current and 880 not in candidate
    assert 848 in candidate and 848 not in current
    assert opportunities(trial, 1, 6, 1000).percentile(95) == 4000
    assert opportunities(base, 1, 6, 1000).percentile(95) == 2000


def test_equal_profile_matches_bench_and_exposes_latency_tradeoff():
    from scan_experiment import EQUAL_MS, equal_order
    from scan_review import SOURCE

    order, _ = firmware_schedule()
    unique = equal_order(order)
    header = SOURCE.with_name("bench.h").read_text()
    assert f"EQUAL_CHANNELS[] = {{{', '.join(map(str, unique))}}};" in header
    assert f"EQUAL_MS = {EQUAL_MS};" in header
    slots = timeline(unique, (EQUAL_MS,), 20)
    assert not missed_periods(slots, unique, range(100, 1025))
    for ch in unique:
        waits = opportunities(slots, 1, ch, 1000)
        assert waits.by(5000) == 1
        assert waits.by(4000) == pytest.approx(5020 / 5200)
        assert waits.percentile(95) == 4000
    assert missed_periods(slots, unique, [1040])
