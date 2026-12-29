"""Full-board antenna coupling and noise coupling with openEMS.

    python3 -m rfaudit.sim_antennas antennas|noise [--mesh 1|2|3|4|5] [--only NAME]

The board is a 1.4 mm FR4 slab on a solid ground sheet that ends where In1 does. No antenna is
specified, so each is ASSUMED: straight quarter-wave wires at J2, J3 and J4, in the plane of
the board, and an inverted F in U40's antenna area tuned near 2.44 GHz.
Coupling is what two matched antennas would pass, so mismatch gets no credit.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .common import Result, judge, load, save
from .fdtd import Case, db20, graded
from .layout_rules import Copper, structure_hash
from .solvers import C0, coupling_db

WHIPS = {"J4": 2.44e9, "J3": 1.03e9, "J2": 0.1275e9}
FINE = {1: 1.5, 2: 1.0, 3: 0.7, 4: 0.5, 5: 0.35}
THICK = 1.4
WIRE = 1.0
S3_BANDS = {"high": (1.75e9, 0.95e9, [0.978e9, 1.09e9, 2.402e9, 2.44e9, 2.48e9])}
# Noise sources: the longest F.Cu part of each net, driven against ground at one end.
TRACES = {"lo": "CLK_LO", "i2s_bit_clock": "I2S_BCLK", "usb": "USB_DP_C", "buck": "BUCK_SW"}


def build(geometry, drive, level, f0, fc, trace=None):
    """Ports are U40, J4, J3, J2, then the noise trace if there is one."""
    fine, wave = FINE[level], C0 / (f0 + fc) * 1e3
    parts = geometry["parts"]
    x0, y0 = geometry["bounds"][0]
    x1, y1 = geometry["bounds"][1]
    case = Case(f0, fc, end=1e-5)
    u40 = parts["U40"][0]
    feed, short, left, right, arm = u40 - 4, u40 - 8, u40 - 9, u40 + 9, y1 + 5
    whips = {r: (parts[r][0], C0 / f * 1e3 / 4 * 0.96) for r, f in WHIPS.items()}
    half, gap = WIRE / 2, 1.0
    xs = [x0, x1, short, feed, feed + WIRE, short + WIRE, left, right]
    xs += [v for x, _ in whips.values() for v in (x - half, x + half)]
    ys = [y0 - gap, y0, y1, y1 + gap, arm, arm + WIRE]
    zs = [0, THICK]
    path = []
    if trace:
        tracks = [t for t in Copper(geometry).tracks(trace) if t[0] == "F.Cu"]
        _, line, width = max(tracks, key=lambda t: t[1].length)
        (ax, ay), (bx, by) = line.coords
        # Snap to the axis it mostly follows
        if abs(ax - bx) >= abs(ay - by):
            ay = by = (ay + by) / 2
            box = [min(ax, bx), ay - width / 2, max(ax, bx), ay + width / 2]
        else:
            ax = bx = (ax + bx) / 2
            box = [ax - width / 2, min(ay, by), ax + width / 2, max(ay, by)]
        path = box
        xs += [box[0], box[2]]
        ys += [box[1], box[3]]
        zs.append(THICK + 0.1855)  # F.Cu above In1
    margin = min(max(wave * 0.3, 25), 250)
    coarse = min(wave / 14, 40)
    top = max(length for _, length in whips.values())
    case.mesh(
        x=graded(xs, fine, coarse, x0 - margin - 8 * coarse, x1 + margin + 8 * coarse),
        y=graded(
            [*ys, *(y0 - gap - length for _, length in whips.values())],
            fine, coarse, y0 - top - margin - 8 * coarse, y1 + margin + 8 * coarse,
        ),
        z=graded(zs, fine, coarse, -margin - 8 * coarse, THICK + margin + 8 * coarse),
    )  # fmt: skip
    # Ground sheet at z = THICK, dielectric below it (and the thin prepreg above for traces)
    board = case.csx.AddMaterial("fr4", epsilon=4.6)
    board.AddBox([x0, y0, 0], [x1, y1, THICK])
    case.metal.AddBox([x0, y0, THICK], [x1, y1, THICK], priority=10)
    if trace:
        thin = case.csx.AddMaterial("prepreg", epsilon=4.74)
        thin.AddBox([x0, y0, THICK], [x1, y1, THICK + 0.1855])
    names = ["U40-antenna", *whips]
    z = THICK
    # Inverted F: short to ground, feed, arm
    case.metal.AddBox([short, y1, z], [short + WIRE, arm, z], priority=10)
    case.metal.AddBox([feed, y1 + gap, z], [feed + WIRE, arm, z], priority=10)
    case.metal.AddBox([short, arm, z], [right, arm + WIRE, z], priority=10)
    case.port([feed, y1, z], [feed + WIRE, y1 + gap, z], "y", drive == names[0])
    for name, (x, length) in whips.items():
        case.metal.AddBox([x - half, y0 - gap - length, z], [x + half, y0 - gap, z], priority=10)
        case.port([x - half, y0 - gap, z], [x + half, y0, z], "y", drive == name)
    if trace:
        names.append(trace)
        a, b, c, d = path
        h = THICK + 0.1855
        case.metal.AddBox([a, b, h], [c, d, h], priority=10)
        end = min(fine, (c - a) if c - a > d - b else (d - b))
        near = [a, b, a + end, d] if c - a > d - b else [a, b, c, b + end]
        case.port([near[0], near[1], THICK], [near[2], near[3], h], "z", drive == trace)
    return case, names


def solve(job):
    geometry, drive, level, f0, fc, freq, trace = job
    case, names = build(geometry, drive, level, f0, fc, trace)
    return drive, names, case.cells, case.run(freq)


def pair(columns, names, a, b, k):
    """Matched coupling between two ports, from the runs that drove each of them."""
    i, j = names.index(a), names.index(b)
    s = np.array([[columns[a][i, k], columns[b][i, k]], [columns[a][j, k], columns[b][j, k]]])
    s[0, 1] = s[1, 0] = (s[0, 1] + s[1, 0]) / 2
    return coupling_db(s)


def antennas(geometry, level):
    f0, fc, freq = S3_BANDS["high"]
    drives = ["U40-antenna", *WHIPS]
    jobs = [(geometry, d, level, f0, fc, freq, None) for d in drives]
    with ProcessPoolExecutor(2) as pool:
        done = list(pool.map(solve, jobs))
    names, columns = done[0][1], {d: s for d, _, _, s in done}
    paths, unequal = {}, {}
    for a in drives:
        for b in drives:
            if a == b:
                continue
            i, j = names.index(a), names.index(b)
            paths[f"{a}>{b}"] = [
                [f / 1e6, round(pair(columns, names, a, b, k), 2)] for k, f in enumerate(freq)
            ]
            ratio = np.abs(columns[a][j] / columns[b][i])
            unequal[f"{a}>{b}"] = [round(float(v), 3) for v in np.abs(db20(ratio))]
    mirror = {a: [round(float(v), 2) for v in db20(columns[a][names.index(a)])] for a in drives}
    return {
        "paths": paths, "reciprocity_db": unequal, "s11_db": mirror, "mesh": level,
        "cells": done[0][2], "mhz": [f / 1e6 for f in freq],
    }  # fmt: skip


NOISE_BANDS = {
    "low": (0.13e9, 0.08e9, [0.118e9, 0.120e9, 0.1275e9, 0.135e9, 0.137e9]),
    "high": (1.75e9, 0.95e9, [0.977e9, 0.979e9, 1.089e9, 1.091e9, 2.4e9, 2.44e9, 2.48e9]),
}


def noise_job(job):
    """One source in one band: what a 50 ohm generator on the trace delivers to each whip."""
    geometry, source, band, level = job
    f0, fc, freq = NOISE_BANDS[band]
    net = TRACES[source]
    _, names, cells, s = solve((geometry, net, level, f0, fc, freq, net))
    return source, {
        name: [[f / 1e6, round(float(db20(s[i, k])), 2)] for k, f in enumerate(freq)]
        for i, name in enumerate(names) if name in WHIPS
    }, cells  # fmt: skip


def noise(geometry, level, only=None):
    jobs = [(geometry, s, b, level) for s in TRACES if only in (None, s) for b in NOISE_BANDS]
    paths = {}
    with ProcessPoolExecutor(2) as pool:
        for source, rows, _ in pool.map(noise_job, jobs):
            for name, points in rows.items():
                paths.setdefault(f"{source}>{name}", []).extend(points)
    return {"paths": paths, "mesh": level}


def finish(folder, geometry, quality):
    """Judge each path on the two finest meshes and write audit/results/coupling.json."""
    runs = [json.loads((folder / f"antennas-m{m}.json").read_text()) for m in (4, 5)]
    if any(r["structure"] != structure_hash(geometry, "antennas") for r in runs):
        raise SystemExit("These antenna runs belong to another layout")
    rough, fine = runs
    paths, results = {}, []
    step, same = (quality[k]["max"] for k in ("mesh_change_s21_db", "reciprocity_db"))
    for name in ("U40-antenna>J4", "U40-antenna>J3", "U40-antenna>J2", "J4>J3", "J3>J2", "J4>J2"):
        for (mhz, a), (_, b), split in zip(
            rough["paths"][name], fine["paths"][name], fine["reciprocity_db"][name]
        ):
            margin = min(step - abs(a - b), same - split)
            text = (
                f"{name} at {mhz:.0f} MHz: {b:.1f} dB. Moves {abs(a - b):.2f} dB between meshes, "
                f"{split:.2f} dB between directions"
            )
            results.append(Result(
                f"coupling/{name}/{mhz:.0f}", "coupling", judge(margin), "SIMULATED", text, margin
            ))  # fmt: skip
        paths[name] = fine["paths"][name]
    save("coupling", fine["structure"], results, paths=paths)


def finish_noise(folder, geometry, quality):
    """Compare the two meshes for each trace and antenna, and write audit/results/noise.json."""
    structure, runs = structure_hash(geometry, "all_copper"), []
    for mesh in (2, 3):
        paths = {}
        for source in TRACES:
            data = json.loads((folder / f"noise-m{mesh}-{source}.json").read_text())
            if data["structure"] != structure:
                raise SystemExit("These noise runs belong to another layout")
            paths |= data["paths"]
        runs.append(paths)
    rough, fine = runs
    limit, results = quality["mesh_change_s21_db"]["max"], []
    for name, points in fine.items():
        moved, mhz = max((abs(a - b), f) for (f, a), (_, b) in zip(rough[name], points))
        shown = ", ".join(f"{b:.0f} dB at {f:.0f}" for f, b in points[:: max(1, len(points) // 4)])
        text = f"{name}: {shown} MHz. Moves up to {moved:.2f} dB between meshes, at {mhz:.0f} MHz"
        margin = limit - moved
        results.append(
            Result(f"noise/{name}", "coupling", judge(margin), "SIMULATED", text, margin)
        )
    save("noise", structure, results, paths=fine)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("antennas", "noise", "finish", "finish-noise"))
    parser.add_argument("--mesh", type=int, choices=FINE, default=2)
    parser.add_argument("--only", choices=TRACES)
    parser.add_argument("--geometry", type=Path, default=Path("build/audit/geometry.json"))
    parser.add_argument("--out", type=Path, default=Path("build/audit/sim"))
    args = parser.parse_args()
    geometry = json.loads(args.geometry.read_text())
    args.out.mkdir(parents=True, exist_ok=True)
    if args.what.startswith("finish"):
        end = finish if args.what == "finish" else finish_noise
        end(args.out, geometry, load("limits.yaml")["solver_quality"])
        return
    if args.what == "antennas":
        result, depends = antennas(geometry, args.mesh), "antennas"
    else:
        result, depends = noise(geometry, args.mesh, args.only), "all_copper"
    result |= {"structure": structure_hash(geometry, depends)}
    name = f"{args.what}-m{args.mesh}{'-' + args.only if args.only else ''}.json"
    (args.out / name).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "structure"}))


if __name__ == "__main__":
    main()
