"""Evaluate periodic Wi-Fi reception opportunities, without predicting RF performance.

    python3 scripts/scan_review.py

An event first occurs at time zero and then repeats. Sweep every millisecond of
the requested hop cycle as the initial phase. Dwell intervals include their start
and exclude their end. No BLE arbitration, packet duration or channel-change delay
is implied. A nonzero guard models discarded time at the start of each visit.
"""

import re
from collections import deque
from dataclasses import dataclass
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "firmware/drone/main/main.cpp"


def firmware_schedule(source=SOURCE):
    """Read the channel order and constant dwell used by the drone firmware."""
    code = source.read_text()
    order = re.search(r"constexpr uint8_t CHANNELS\[\]\s*=\s*\{([\d,\s]+)\};", code)
    dwell = re.search(r"constexpr uint32_t DWELL_MS\s*=\s*(\d+);", code)
    if not order or not dwell:
        raise ValueError("Recheck the timing model against the current scan implementation")
    return tuple(int(x) for x in order[1].split(",")), int(dwell[1])


@dataclass(frozen=True)
class Opportunities:
    # Times use milliseconds. None means the phase never reaches a listening slot.
    waits: tuple[int | None, ...]

    def by(self, deadline):
        return sum(w is not None and w <= deadline for w in self.waits) / len(self.waits)

    def percentile(self, percent):
        """Nearest rank, counting missed phases after all finite waits."""
        if not 1 <= percent <= 100:
            raise ValueError("percent must be an integer from 1 to 100")
        rank = (len(self.waits) * percent + 99) // 100
        found = sorted(w for w in self.waits if w is not None)
        return found[rank - 1] if rank <= len(found) else None


def opportunities(order, dwell, channel, interval, guard=0):
    """Find first waits for all initial phases in linear time, including permanent misses."""
    if not order or interval <= 0 or not 0 <= guard < dwell:
        raise ValueError("Need a nonempty schedule, positive interval and 0 <= guard < dwell")
    cycle = len(order) * dwell
    waits = [None] * cycle
    queue = deque()
    for slot, tuned in enumerate(order):
        if tuned == channel:
            for phase in range(slot * dwell + guard, (slot + 1) * dwell):
                waits[phase] = 0
                queue.append(phase)

    # One earlier broadcast would have landed at 'prev'. Work backwards from every
    # hit. A disconnected cycle of misses can never reach a hit at this interval.
    while queue:
        phase = queue.popleft()
        prev = (phase - interval) % cycle
        if waits[prev] is None:
            waits[prev] = waits[phase] + interval
            queue.append(prev)
    return Opportunities(tuple(waits))


def main():
    order, dwell = firmware_schedule()
    unique = tuple(dict.fromkeys(order))
    print("Ideal periodic Wi-Fi timing only. All times in ms. '-' means unreachable.")
    for name, schedule in (("Firmware", order), ("Equal visits", unique)):
        print(f"\n{name} {schedule}, {dwell} per channel")
        print("channel  interval     by 5s    never      p50      p95      max")
        for channel in unique:
            for interval in (440, 500, 550, 880, 900, 1000, 1024):
                row = opportunities(schedule, dwell, channel, interval)
                never = row.waits.count(None) / len(row.waits)
                values = [row.percentile(p) for p in (50, 95, 100)]
                times = " ".join(f"{'-' if w is None else w:>8}" for w in values)
                print(f"{channel:7} {interval:9} {row.by(5000):9.2%} {never:8.2%} {times}")


if __name__ == "__main__":
    main()
