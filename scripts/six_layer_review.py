# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2.0,<3", "scipy>=1.14,<2", "shapely>=2.1,<3"]
# ///
"""Cross-check the two saved PCB extracts using make six-layer-review."""

import csv
import json
from contextlib import redirect_stdout
from hashlib import sha256
from pathlib import Path

import amplifier_returns as returns
import numpy as np
import rail_copper as rail
import shapely as sh
from isolation_analysis import shapes
from parts import BOARD_NAME, HARDWARE_DIR

ROOT = Path("build/six-layer")


def load(path, pcb):
    data = json.loads(path.read_text())
    if data["board_sha256"] != sha256(pcb.read_bytes()).hexdigest():
        raise ValueError(f"Stale {path}")
    return data


def lands(data):
    """Report even same-net rings touching solder lands on either side."""
    pads = data["pads"]
    polygons = [shapes(rows) for *_, rows in pads]
    tree = sh.STRtree(polygons)
    hits = set()
    for net, center, width, drill in data["vias"]:
        point = sh.Point(center)
        for i in tree.query(point, predicate="dwithin", distance=width / 2 + 1e-6):
            layer, _, name, *_ = pads[i]
            edge = point.distance(polygons[i])
            hits.add((layer, name, net, *center, width, drill, round(edge - drill / 2, 6)))
    return hits


def study():
    rail.verify_solver()
    results = {}
    for name, directory in (("control", HARDWARE_DIR), ("trial", ROOT / "hardware")):
        path = directory / (BOARD_NAME + ".kicad_pcb")
        data = load(Path("build/isolation-audit") / (name + ".json"), path)
        hits = lands(data)
        results[name] = hits
        with (ROOT / name / "land-check.csv").open("w", newline="") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(
                ["layer", "pad", "net", "x_mm", "y_mm", "diameter_mm", "drill_mm", "hole_gap_mm"]
            )
            out.writerows(sorted(hits))
        print(name, "ring contacts", len(hits), "drill overlaps", sum(r[-1] < 0 for r in hits))
        board = rail.read_extract(ROOT / name / "rail.json", path)
        previous = None
        for pitch in (0.1, 0.05):
            drops = rail.drops(board, pitch) @ rail.LOADS
            print(name, pitch, "mm grid, U40 U41 FB5 relative to R115 in mV", drops.round(4))
            if previous is not None and np.max(np.abs(previous - drops)) > 0.05:
                raise ValueError("Refine the power grids before interpreting the comparison")
            previous = drops
    new = results["trial"] - results["control"]
    if new:
        raise ValueError(f"New via lands intersect pads. Inspect {sorted(new)}")
    print("No new via ring contacts. Existing overlaps require assembly review.")
    data = load(ROOT / "amplifiers.json", ROOT / "hardware" / (BOARD_NAME + ".kicad_pcb"))
    for ref in ("U4", "U46"):
        returns.evaluate(data, ref)
    returns.protection(data)


if __name__ == "__main__":
    path = ROOT / "copper-check.txt"
    with path.open("w") as out, redirect_stdout(out):
        study()
    print(path.read_text())
