"""Compare a bounded dwell experiment with the actual C5 timing request.

    python3 scripts/scan_experiment.py

The first part of each slot is blanked to model a hypothetical settling time.
No BLE arbitration, propagation, decode or radio measurements are included.
"""

from math import gcd

from scan_review import firmware_schedule, opportunities

TRIAL_MS = (140, 220, 240, 240, 220)  # one duration per complete sweep, in 20 ms steps
INTERVALS = (440, 500, 550, 800, 880, 900, 1000, 1024)


EQUAL_MS = 1040


def equal_order(order):
    """Keep the production channel order but visit each channel just once."""
    return tuple(dict.fromkeys(order))


def timeline(order, sweeps, guard):
    """Expand a repeating scan into 1 ms slots. None means no listening."""
    if not order or not sweeps or not 0 <= guard < min(sweeps):
        raise ValueError("Need channels and sweeps longer than the nonnegative guard")
    slots = []
    for dwell in sweeps:
        for channel in order:
            slots.extend([None] * guard)
            slots.extend([channel] * (dwell - guard))
    return slots


def missed_periods(slots, channels, periods):
    """Find intervals with at least one permanently missed phase on any channel.

    Repeated events visit exactly one residue class modulo gcd(cycle, interval).
    Every class must contain at least one opportunity on each channel.
    """
    coverage = {}
    missed = {}
    for period in periods:
        size = gcd(len(slots), period)
        if size not in coverage:
            residues = {ch: set() for ch in channels}
            for i, channel in enumerate(slots):
                if channel in residues:
                    residues[channel].add(i % size)
            coverage[size] = min(map(len, residues.values())) / size
        if coverage[size] < 1:
            missed[period] = 1 - coverage[size]
    return missed


def main():
    order, dwell = firmware_schedule()
    channels = sorted(set(order))
    print("Ideal timing only. All units ms. '-' means p95 is unreachable.")
    for guard in (0, 20):
        for visits, sweeps in (
            (order, (dwell,)),
            (order, TRIAL_MS),
            (equal_order(order), (EQUAL_MS,)),
        ):
            slots = timeline(visits, sweeps, guard)
            print(f"\nVisits {visits}, sweeps {sweeps}, guard {guard}, cycle {len(slots)}")
            missed = missed_periods(slots, channels, range(100, 1025))
            print("Worst channel permanently missed fraction by event interval:")
            print(", ".join(f"{p}: {v:.2%}" for p, v in missed.items()) or "none")
            print("interval  min_by_5s  max_p95  ch6_p95")
            for interval in INTERVALS:
                rows = {c: opportunities(slots, 1, c, interval) for c in channels}
                by_five = min(row.by(5000) for row in rows.values())
                tails = [row.percentile(95) for row in rows.values()]
                worst = "-" if None in tails else max(tails)
                six = rows[6].percentile(95)
                print(f"{interval:8} {by_five:10.2%} {worst:8} {six if six is not None else '-':8}")


if __name__ == "__main__":
    main()
