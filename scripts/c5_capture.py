"""Check a saved C5 USB diagnostic capture. This cannot infer missed broadcasts or RF airtime."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

SOURCES = ("w1", "w6", "w11", "w44", "w149", "w?", "b1", "bc", "b?")
COLUMNS = ("callbacks", "payloads", "queue_drops", "uart_accepted", "uart_errors")
FRAGMENTS = ("incomplete", "replaced", "overflow", "truncated")
PROFILES = {"ble"} | {
    f"{radio}-{mode}" for radio in ("wifi", "both") for mode in ("hop", "vary", 1, 6, 11, 44, 149)
}


def read_rows(lines):
    """One uninterrupted capture. Never hide a lost row, reboot, wrap or USB overrun."""
    previous = None
    for i, row in enumerate(csv.reader(lines), 1):
        if len(row) < 5 or row[0] != "T01":
            raise ValueError(f"Line {i} is not a C5 bench record")
        seq, loss = map(int, row[1:3])
        if min(seq, loss) < 0 or (previous is not None and (seq, loss) != previous):
            raise ValueError(f"Line {i} has a sequence gap, reboot or dropped USB record")
        previous = seq + 1, loss
        yield row[3:]


def snapshot(rows, timestamp):
    values = {}
    for expected in ("F", *SOURCES):
        row = next(rows, [])
        kind = "F" if expected == "F" else "C"
        if len(row) < 3 or row[0] != kind or row[1] != timestamp:
            raise ValueError("Incomplete status block")
        if kind == "C" and row[2] != expected:
            raise ValueError(f"Missing counter row for {expected}")
        names = FRAGMENTS if kind == "F" else COLUMNS
        fields = row[2:] if kind == "F" else row[3:]
        values[expected] = Counter(dict(zip(names, map(int, fields), strict=True)))
        if min(values[expected].values()) < 0:
            raise ValueError("Negative counter")
    return values


def analyze(lines):
    """Counter deltas span complete status snapshots. Hop diagnostics cover the whole file."""
    rows = read_rows(lines)
    profile = first = latest = None
    previous_time = -1
    emitted = 0
    radios = set()
    last_tune = None
    hops = defaultdict(Counter)
    uart = defaultdict(Counter)
    status = Counter()
    for row in rows:
        match row:
            case ["S", t, mode, ble, cc_result, country, band_result, _band, read, actual]:
                if mode not in PROFILES or (profile is not None and mode != profile):
                    raise ValueError("Invalid or changed profile")
                if int(t) <= previous_time or int(t) < emitted:
                    raise ValueError("Status time did not advance")
                profile = mode
                previous_time = emitted = int(t)
                status["snapshots"] += 1
                if not mode.startswith("wifi-") and int(ble) != 1:
                    status["ble_not_ready"] += 1
                if mode != "ble":
                    if int(cc_result) or not country or int(band_result) or int(read):
                        status["wifi_read_errors"] += 1
                    fixed = mode.split("-")[1]
                    if fixed.isdigit() and not int(read) and int(actual) != int(fixed):
                        status["wrong_fixed_channel"] += 1
                current = snapshot(rows, t)
                for source, counts in current.items():
                    if any(counts.values()):
                        radios.add("b" if source == "F" else source[0])
                    # UART counts are updated by this loop only. A callback may add
                    # a payload while the snapshot is read, but cannot transmit it.
                    if counts["uart_accepted"] + counts["uart_errors"] > counts["payloads"]:
                        raise ValueError("Impossible UART count")
                if latest is not None:
                    for source, counts in current.items():
                        if not counts >= latest[source]:
                            raise ValueError("Counter reset or wrap")
                        for name in ("uart_accepted", "uart_errors"):
                            if counts[name] - latest[source][name] != uart[source][name]:
                                raise ValueError("Delivery records disagree with UART counters")
                    uart.clear()
                else:
                    start = int(t)
                    first = current
                latest = current
            case ["H", before, after, done, channel, dwell, result, read, actual]:
                radios.add("w")
                if not (emitted <= int(before) <= int(after) <= int(done)) or int(dwell) < 0:
                    raise ValueError("Invalid channel switch timing")
                emitted = int(done)
                if last_tune:
                    previous, finished, matched = last_tune
                    span = int(before) - finished
                    if span < 0:
                        raise ValueError("Retune timestamps went backwards")
                    if matched:
                        prior = hops[previous]
                        prior["finished_visits"] += 1
                        prior["configured_us"] += span
                        prior["min_visit_us"] = min(prior.get("min_visit_us", span), span)
                        prior["max_visit_us"] = max(prior["max_visit_us"], span)
                last_tune = (
                    channel,
                    int(done),
                    not int(result) and not int(read) and int(actual) == int(channel),
                )
                h = hops[channel]
                h["attempts"] += 1
                h["set_errors"] += bool(int(result))
                h["read_errors"] += bool(int(read))
                h["mismatches"] += not int(read) and int(actual) != int(channel)
                h["max_set_us"] = max(h["max_set_us"], int(after) - int(before))
            case ["D", received, sent, source, link, counter, rssi, ok]:
                if (
                    source not in SOURCES
                    or (source.startswith("w") != (link in {"2", "3"}))
                    or int(sent) < emitted
                    or ok not in ("0", "1")
                    or not 0 <= int(received) <= int(sent)
                    or not -128 <= int(rssi) <= 127
                    or not 0 <= int(link) <= 3
                    or not 0 <= int(counter) <= 255
                ):
                    raise ValueError("Invalid delivery record")
                emitted = int(sent)
                radios.add(source[0])
                if latest is not None:
                    if source.startswith("b") and int(rssi) == 127:
                        status["ble_rssi_unavailable"] += 1
                    uart[source]["uart_accepted" if ok == "1" else "uart_errors"] += 1
            case _:
                raise ValueError(f"Unexpected C5 record {row[:2]}")
    if status["snapshots"] < 2:
        raise ValueError("Need two complete snapshots")
    if (profile == "ble" and "w" in radios) or (profile.startswith("wifi-") and "b" in radios):
        raise ValueError("Activity on disabled radio")
    if any(any(counts.values()) for counts in uart.values()):
        raise ValueError("End the capture with a status block after the last delivery")
    deltas = {
        source: {k: v - first[source][k] for k, v in counters.items()}
        for source, counters in latest.items()
    }
    return {
        "profile": profile,
        "elapsed_us": previous_time - start,
        "status": status,
        "tunes": hops,
        "fragment_delta": deltas.pop("F"),
        "receiver_delta": deltas,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    try:
        with args.capture.open(newline="") as stream:
            print(json.dumps(analyze(stream), indent=2))
    except (ValueError, csv.Error, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
