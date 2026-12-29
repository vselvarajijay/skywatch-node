"""Buck input loop inductance with FastHenry, LO to mixer input capacitance with FasterCap."""

import json
import re
import subprocess
import tempfile
from math import pi
from pathlib import Path

import numpy as np
import shapely as sh

from .common import ROOT, Result, judge, load, save
from .layout_rules import Copper
from .run import structure

EPS0 = 8.8541878128e-12


def nearest_via(copper, at):
    return min((p for p, _ in copper.vias("GND")), key=lambda p: sh.Point(p).distance(sh.Point(at)))


def buck_loop(copper, cells):
    """C120 to U43.4 on F.Cu, back from U43.2 through In1 to C120.2. The chip is a short."""
    pads = {name: at for name, at, _ in copper.pads()}
    height, *_ = copper.dielectric()
    vin, gnd, cap, cap_gnd = (pads[n] for n in ("U43.4", "U43.2", "C120.1", "C120.2"))
    v1, v2 = nearest_via(copper, gnd), nearest_via(copper, cap_gnd)
    points = {"N1": cap, "N2": vin, "N3": gnd, "N4": v1, "N5": v2, "N6": cap_gnd}
    x = [p[0] for p in points.values()]
    y = [p[1] for p in points.values()]
    x0, x1, y0, y1 = min(x) - 2, max(x) + 2, min(y) - 2, max(y) + 2
    z = -(height + 0.035)
    text = ["* buck input loop", ".Units mm", ".Default sigma=5.8e4 nhinc=1 nwinc=5"]
    text += [
        f"G1 x1={x0} y1={y0} z1={z} x2={x1} y2={y0} z2={z} x3={x1} y3={y1} z3={z} thick=0.035",
        f"+ seg1={cells} seg2={int(cells * (y1 - y0) / (x1 - x0)) + 1}",
        f"+ Ng1 ({v1[0]},{v1[1]},{z}) Ng2 ({v2[0]},{v2[1]},{z})",
    ]
    text += [f"{n} x={p[0]} y={p[1]} z=0" for n, p in points.items()]
    text += [
        "E1 N1 N2 w=0.6 h=0.035",
        "E2 N2 N3 w=0.6 h=0.035",  # through U43
        "E3 N3 N4 w=0.5 h=0.035",
        "E4 N5 N6 w=0.5 h=0.035",
        f"Nv1 x={v1[0]} y={v1[1]} z={z / 2}",
        "E5 N4 Nv1 w=0.25 h=0.25 nwinc=1",
        f"Nb1 x={v1[0]} y={v1[1]} z={z}",
        ".equiv Nb1 Ng1",
        "E6 Nv1 Nb1 w=0.25 h=0.25 nwinc=1",
        f"Nv2 x={v2[0]} y={v2[1]} z={z / 2}",
        "E7 N5 Nv2 w=0.25 h=0.25 nwinc=1",
        f"Nb2 x={v2[0]} y={v2[1]} z={z}",
        ".equiv Nb2 Ng2",
        "E8 Nv2 Nb2 w=0.25 h=0.25 nwinc=1",
        ".external N1 N6",
        ".freq fmin=1e8 fmax=1e8 ndec=1",
        ".end",
    ]
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "loop.inp").write_text("\n".join(text) + "\n")
        run = subprocess.run(["fasthenry", "loop.inp"], cwd=folder, capture_output=True, text=True)
        if "All impedance matrices dumped" not in run.stdout:
            raise RuntimeError(run.stdout[-1200:])
        matrix = (Path(folder) / "Zc.mat").read_text()
    reactance = float(re.findall(r"([-+\d.e]+)j", matrix)[-1])
    return abs(reactance) / 2 / pi / 1e8 * 1e9


def panels(shape, z, name, size, edge):
    """Cover a flat conductor with triangles of `size` mm at `edge`, larger further away."""
    shape, rows, start = sh.simplify(shape, 0.005), [], 0.8
    x0, y0, x1, y1 = shape.bounds
    cells = [(x, y, start) for x in np.arange(x0, x1, start) for y in np.arange(y0, y1, start)]
    while cells:
        x, y, side = cells.pop()
        cell = sh.box(x, y, x + side, y + side)
        if not cell.intersects(shape):
            continue
        if side > max(size, cell.distance(edge)):
            h = side / 2
            cells += [(x, y, h), (x + h, y, h), (x, y + h, h), (x + h, y + h, h)]
            continue
        for part in sh.get_parts(cell & shape):
            if part.geom_type != "Polygon" or part.area < 1e-8:
                continue
            for triangle in sh.get_parts(sh.constrained_delaunay_triangles(part)):
                if triangle.area < 1e-9:
                    continue
                corners = list(triangle.exterior.coords)[:3]
                text = " ".join(f"{x / 1e3:.8f} {y / 1e3:.8f} {z / 1e3:.8f}" for x, y in corners)
                rows.append(f"T {name} {text}")
    return rows


def lo_to_mixer(copper, size):
    """Capacitance from LO_IN to MIX_RF over ground, in fF. Everything sits in Dk 4.74 / 2 + 0.5."""
    height, dk, *_ = copper.dielectric()
    window = sh.box(136.5, 123.5, 144.5, 131.5)

    def metal(net):
        shapes = [t.buffer(w / 2) for la, t, w in copper.tracks(net) if la == "F.Cu"]
        return sh.union_all([*shapes, *(s for *_, s in copper.pads(net))]) & window

    lo, mixer = metal("LO_IN"), metal("MIX_RF")
    near = lo.union(mixer).buffer(1.5)
    ground = (copper.plane("F.Cu") & near).difference(lo.union(mixer).buffer(0.05))
    edge = lo.union(mixer).boundary
    files = {
        "lo.qui": panels(lo, height, "lo", size, edge),
        "mixer.qui": panels(mixer, height, "mixer", size, edge),
        "ground.qui": panels(near.envelope, 0, "ground", size, edge)
        + panels(ground, height, "ground", size, edge),
    }
    effective = (dk + 1) / 2  # copper on a surface sees half dielectric, half air
    with tempfile.TemporaryDirectory() as folder:
        listing = ["* LO to mixer"]
        for name, rows in files.items():
            (Path(folder) / name).write_text("\n".join([f"0 {name}", *rows]) + "\n")
            listing.append(f"C {name} {effective} 0 0 0")
        (Path(folder) / "case.lst").write_text("\n".join(listing) + "\n")
        run = subprocess.run(
            ["FasterCap", "-b", "case.lst", "-a0.01"],
            cwd=folder,
            capture_output=True,
            text=True,
        )
    if run.returncode:
        raise RuntimeError(run.stdout[-1500:])
    rows = re.findall(r"g\d+_(\w+)((?:\s+[-+\d.e]+)+)", run.stdout)[-3:]
    names = [n for n, _ in rows]
    values = [[float(v) for v in r.split()] for _, r in rows]
    return -values[names.index("lo")][names.index("mixer")] * 1e15


def main():
    geometry = json.loads((ROOT / "build/audit/geometry.json").read_text())
    copper, results = Copper(geometry), []
    loops = [buck_loop(copper, n) for n in (12, 20, 30)]
    caps = [lo_to_mixer(copper, s) for s in (0.1, 0.05, 0.025)]
    moved = [abs(v[-1] / v[-2] - 1) * 100 for v in (loops, caps)]
    shown = ["/".join(f"{x:.2f}" for x in v) for v in (loops, caps)]
    text = (
        f"Buck input loop: {loops[-1]:.2f} nH (meshes {shown[0]}). No published limit, compare only"
    )
    data = {"nh": loops, "moved_pct": moved[0]}
    results.append(
        Result(
            "extraction/buck-loop", "extraction", "INFO", "SIMULATED", text, -loops[-1], "nH", data
        )
    )
    text = f"LO_IN to MIX_RF at U5: {caps[-1]:.1f} fF (meshes {shown[1]}). Compare only"
    data = {"ff": caps, "moved_pct": moved[1]}
    results.append(
        Result(
            "extraction/lo-mixer", "extraction", "INFO", "SIMULATED", text, -caps[-1], "fF", data
        )
    )
    limit = load("limits.yaml")["solver_quality"]["mesh_change_pct"]["max"]
    for name, change in zip(("buck-loop", "lo-mixer"), moved):
        text = f"{name}: {change:.2f} % between the two finest meshes, {limit} % allowed"
        margin = limit - change
        results.append(
            Result(
                f"extraction/mesh/{name}",
                "extraction",
                judge(margin),
                "SIMULATED",
                text,
                margin,
                "%",
            )
        )
    save("extraction", structure(geometry, "all_copper"), results)


if __name__ == "__main__":
    main()
