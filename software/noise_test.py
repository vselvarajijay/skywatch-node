#!/usr/bin/env python3
"""Measure how much a nearby computer raises the airband noise.

    python3 noise_test.py measure --condition idle --output results/idle.json
    python3 noise_test.py measure --condition idle --rtl-sdr --output results/idle-rtl.json
    python3 noise_test.py compare results/baseline.json results/idle.json

The conditions, method and limits are in docs/radio-board-test-plan.md. The limits were set
before any board was built. Not yet run on real hardware.
"""

import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

CHANNELS_KHZ = tuple(range(118_000, 137_001, 25))
READINGS = 5  # per channel; the median is kept
GUARD_KHZ = range(124_900, 125_101, 25)  # around the gigabit Ethernet clock

# Rise over the baseline, in dB. Change them only together with the test plan, and never after
# seeing results.
MEDIAN_LIMIT = 3
CHANNEL_LIMIT = 6
BAD_CHANNELS_LIMIT = 0.02  # share of channels allowed above CHANNEL_LIMIT
GUARD_LIMIT = 6


def measure_board(board, sleep=time.sleep):
    """Return {channel in kHz: level in dBµV at the receiver chip}."""
    board.ask("gain high")
    levels = {}
    for khz in CHANNELS_KHZ:
        board.ask(f"tune {khz // 1000}.{khz % 1000:03}")
        sleep(0.05)
        levels[khz] = statistics.median(int(board.ask("measure")["level"]) for _ in range(READINGS))
    board.ask("off")
    return levels


def read_rtl_power(text):
    """Turn rtl_power's CSV into {channel in kHz: dB}, keeping the median of its sweeps."""
    readings = {khz: [] for khz in CHANNELS_KHZ}
    for line in text.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) < 7:
            continue
        low, step = float(parts[2]), float(parts[4])
        for index, value in enumerate(parts[6:]):
            khz = round((low + index * step) / 25_000) * 25
            if khz in readings and value not in ("nan", "-nan"):
                readings[khz].append(float(value))
    missing = [khz for khz, values in readings.items() if not values]
    if missing:
        raise ValueError(f"no reading for {len(missing)} channels")
    return {khz: statistics.median(values) for khz, values in readings.items()}


def measure_rtl_sdr(seconds=60, gain=30):
    command = ["rtl_power", "-f", "118M:137.025M:12.5k", "-g", str(gain), "-i", "10"]
    result = subprocess.run(
        [*command, "-e", str(seconds), "-"], check=True, capture_output=True, text=True
    )
    return read_rtl_power(result.stdout)


def compare(baseline, test):
    """Return (rows, passed). Each row is (what, value, limit, passed)."""
    if baseline["receiver"] != test["receiver"]:
        raise ValueError("compare two files from the same receiver")
    rise = {int(khz): level - baseline["levels"][khz] for khz, level in test["levels"].items()}
    bad = sorted(khz for khz, value in rise.items() if value > CHANNEL_LIMIT)
    share = len(bad) / len(rise)
    rows = [
        ("Median rise, dB", statistics.median(rise.values()), MEDIAN_LIMIT),
        (f"Share of channels up more than {CHANNEL_LIMIT} dB", share, BAD_CHANNELS_LIMIT),
        ("Largest rise near 125 MHz, dB", max(rise[khz] for khz in GUARD_KHZ), GUARD_LIMIT),
    ]
    rows = [(what, round(value, 3), limit, value <= limit) for what, value, limit in rows]
    return rows, bad, all(row[3] for row in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    measuring = commands.add_parser("measure")
    measuring.add_argument("--condition", required=True, help="a name from the test plan")
    measuring.add_argument("--output", type=Path, required=True)
    measuring.add_argument("--rtl-sdr", action="store_true", help="use an RTL-SDR instead")
    comparing = commands.add_parser("compare")
    comparing.add_argument("baseline", type=Path)
    comparing.add_argument("test", type=Path)
    args = parser.parse_args()

    if args.command == "compare":
        rows, bad, passed = compare(
            *(json.loads(p.read_text()) for p in (args.baseline, args.test))
        )
        for what, value, limit, good in rows:
            print(f"{'PASS' if good else 'FAIL'}  {what}: {value} (limit {limit})")
        if bad:
            print("Channels up most:", ", ".join(f"{khz / 1000:.3f}" for khz in bad))
        sys.exit(0 if passed else 1)

    if args.output.exists():
        parser.error(f"{args.output} exists")
    if args.rtl_sdr:
        levels = measure_rtl_sdr()
    else:
        import radio_board

        with radio_board.opened(radio_board.CONTROL) as port:
            levels = measure_board(radio_board.Board(port))
    result = {
        "receiver": "rtl-sdr" if args.rtl_sdr else "board",
        "condition": args.condition,
        "time": time.time(),
        "levels": levels,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=1) + "\n")
    print(f"{args.output}: median {statistics.median(levels.values()):.1f}")


if __name__ == "__main__":
    main()
