"""Score one validated reference run. See docs/rev-e/reception.md for alignment rules."""

import argparse
import csv
import json
from math import ceil, sqrt
from statistics import NormalDist


def wilson(valid, total):
    """Two-sided 95% Wilson score interval for independent Bernoulli trials."""
    if not 0 <= valid <= total or total <= 0:
        raise ValueError("Invalid counts")
    p = valid / total
    z = NormalDist().inv_cdf(0.975)
    scale = 1 + z**2 / total
    center = (p + z**2 / (2 * total)) / scale
    radius = z / scale * sqrt((p * (1 - p) + z**2 / (4 * total)) / total)
    return (0 if valid == 0 else center - radius, 1 if valid == total else center + radius)


def classify(bounds, target):
    low, high = bounds
    if low >= target:
        return "meets"
    return "misses" if high < target else "inconclusive"


def read_rows(lines, fields):
    rows = csv.reader(lines, strict=True)
    if next(rows, []) != fields:
        raise ValueError(f"Expected columns {fields}")
    for row in rows:
        if len(row) != len(fields) or any(not s or s != s.strip() for s in row):
            raise ValueError(f"Malformed row {rows.line_num}")
        yield row


def score(reference, observations, kind, planned):
    """Join independently aligned, content-validated observations to a fixed denominator."""
    if kind not in {"mode-s", "uat", "rid"}:
        raise ValueError("Unknown test kind")
    if planned <= 0:
        raise ValueError("Declare a positive reference count")
    ids = list(read_rows(reference, ["run", "trial"]))
    if len(ids) != planned or len({trial for _, trial in ids}) != planned:
        raise ValueError("Reference count mismatch or duplicate trial")
    run = ids[0][0]
    if any(name != run for name, _ in ids):
        raise ValueError("One run at a time")
    first = dict.fromkeys(trial for _, trial in ids)
    repeats = 0
    for name, trial, latency in read_rows(observations, ["run", "trial", "latency_us"]):
        if name != run or trial not in first:
            raise ValueError("Unmatched observation, reconcile before scoring")
        if not latency.isascii() or not latency.isdecimal():
            raise ValueError("Latency must be a nonnegative integer in microseconds")
        elapsed = int(latency)
        if first[trial] is not None:
            repeats += 1
            elapsed = min(elapsed, first[trial])
        first[trial] = elapsed
    found = sorted(t for t in first.values() if t is not None)
    valid = sum(t <= 5_000_000 for t in found) if kind == "rid" else len(found)
    bounds = wilson(valid, planned)
    targets = (0.95,) if kind == "rid" else (0.90, 0.95)
    result = {
        "run": run,
        "kind": kind,
        "trials": planned,
        "success": valid,
        "missing": planned - len(found),
        "late": len(found) - valid,
        "repeat_records": repeats,
        "fraction": valid / planned,
        "wilson_95": bounds,
        "probability_only": {str(p): classify(bounds, p) for p in targets},
    }
    if kind == "rid":
        # Missing observations sort as infinite latency. Do not hide them by reporting
        # a conditional percentile of successful detections.
        for q in (50, 95):
            rank = ceil(q * planned / 100)
            result[f"p{q}_us"] = found[rank - 1] if rank <= len(found) else None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("mode-s", "uat", "rid"))
    parser.add_argument("reference", type=argparse.FileType("r"))
    parser.add_argument("observations", type=argparse.FileType("r"))
    parser.add_argument("--planned", type=int, required=True)
    args = parser.parse_args()
    try:
        print(
            json.dumps(score(args.reference, args.observations, args.kind, args.planned), indent=2)
        )
    except (ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
