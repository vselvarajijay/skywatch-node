"""The J3 connector pad and its bends, solved twice: finite elements in Palace, FDTD in openEMS.

J3 carries both aircraft bands and its wide pad is the largest step in any feed. The two methods
share only the copper outlines, so agreement checks both. Perfect metal in a closed box, no
connector body, as in docs/six-layer-study/em-trial.md. Runs in the skywatch-audit-palace image.
"""

import csv
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .common import ROOT, Result, judge, load, save
from .layout_rules import Copper, structure_hash

sys.path[:0] = [str(ROOT / "scripts")]
from field_trial_geometry import extract  # noqa: E402

GHZ = (0.978, 1.09)
SIDE, END, TOP = 2.2, 2.4, 3.4


def launch(geometry):
    front = [t for t in geometry["tracks"] if t[0] == "F.Cu"]
    data = {
        "planes": {
            layer: [p for la, n, ps in geometry["planes"] if (la, n) == (layer, "GND") for p in ps]
            for layer in ("F.Cu", "In1.Cu")
        },
        "tracks": [(n, tuple(a), tuple(b), w) for _, n, a, b, w in front],
        "pads": [(key, n, at, ps) for la, n, key, at, ps in geometry["pads"] if la == "F.Cu" and n],
        "vias": [(n, tuple(p), d, h) for n, p, d, h in geometry["vias"]],
    }
    return extract(data, True)


def boxes(ports, length):
    """Port 1 at the connector end, port 2 where ANT2 leaves the crop: (x0, x1, y)."""
    (c1, w1), (c2, w2) = ports
    return (c1 - w1 / 2, c1 + w1 / 2, 0.0), (c2 - w2 / 2, c2 + w2 / 2, length)


def palace(shape, stack, size, order=2):
    import gmsh

    ports, contours, vias, length = shape
    height, dk, _, thick = stack
    x = [p[0] for _, ring in contours for p in ring]
    x0, x1, y0, y1 = min(x) - SIDE, max(x) + SIDE, -END, length + END
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    occ = gmsh.model.occ
    slab = occ.addBox(x0, y0, 0, x1 - x0, y1 - y0, height)
    air = occ.addBox(x0, y0, height, x1 - x0, y1 - y0, TOP - height)

    def solid(ring):
        points = [occ.addPoint(a, b, height) for a, b in ring]
        lines = [occ.addLine(a, b) for a, b in zip(points, points[1:] + points[:1])]
        face = occ.addPlaneSurface([occ.addCurveLoop(lines)])
        return [e for e in occ.extrude([(2, face)], 0, 0, thick) if e[0] == 3]

    metal = [e for is_air, ring in contours if not is_air for e in solid(ring)]
    holes = [e for is_air, ring in contours if is_air for e in solid(ring)]
    metal = occ.cut(metal, holes)[0] if holes else metal
    metal += [(3, occ.addCylinder(a, b, 0, 0, 0, height, r)) for a, b, r in vias]
    space = occ.cut([(3, slab), (3, air)], metal)[0]
    faces = []
    for a, b, y in boxes(ports, length):
        corners = [occ.addPoint(*p) for p in ((a, y, 0), (b, y, 0), (b, y, height), (a, y, height))]
        lines = [occ.addLine(p, q) for p, q in zip(corners, corners[1:] + corners[:1])]
        faces.append((2, occ.addPlaneSurface([occ.addCurveLoop(lines)])))
    _, made = occ.fragment(space, faces)
    occ.synchronize()
    volumes = {t for piece in made[: len(space)] for _, t in piece}
    in_slab = [t for t in volumes if gmsh.model.getBoundingBox(3, t)[5] < height + 1e-3]
    port_faces = [[t for _, t in piece] for piece in made[len(space) :]]
    skin = {abs(t) for _, t in gmsh.model.getBoundary([(3, t) for t in volumes], combined=True)}
    gmsh.model.addPhysicalGroup(3, in_slab, 1)
    gmsh.model.addPhysicalGroup(3, sorted(volumes - set(in_slab)), 2)
    gmsh.model.addPhysicalGroup(2, sorted(skin - {t for f in port_faces for t in f}), 3)
    for i, tags in enumerate(port_faces):
        gmsh.model.addPhysicalGroup(2, tags, 4 + i)
    field = gmsh.model.mesh.field
    near = field.add("Box")
    for key, value in dict(VIn=size, VOut=1.2, XMin=-2, XMax=5, YMin=-0.3, YMax=length + 0.3,
                           ZMin=0, ZMax=height + thick, Thickness=2.5).items():  # fmt: skip
        field.setNumber(near, key, value)
    field.setAsBackgroundMesh(near)
    for option in ("ExtendFromBoundary", "FromPoints", "FromCurvature"):
        gmsh.option.setNumber(f"Mesh.MeshSize{option}", 0)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
    gmsh.model.mesh.generate(3)
    elements = sum(len(t) for t in gmsh.model.mesh.getElements(3)[1])
    with tempfile.TemporaryDirectory() as folder:
        gmsh.write(f"{folder}/launch.msh")
        gmsh.finalize()
        config = {
            "Problem": {"Type": "Driven", "Verbose": 1, "Output": "out"},
            "Model": {"Mesh": "launch.msh", "L0": 1e-3},
            "Domains": {"Materials": [
                {"Attributes": [1], "Permeability": 1.0, "Permittivity": dk, "LossTan": 0.0},
                {"Attributes": [2], "Permeability": 1.0, "Permittivity": 1.0, "LossTan": 0.0},
            ]},
            "Boundaries": {
                "PEC": {"Attributes": [3]},
                "LumpedPort": [
                    {"Index": 1, "R": 50.0, "Excitation": 1, "Attributes": [4], "Direction": "+Z"},
                    {"Index": 2, "R": 50.0, "Attributes": [5], "Direction": "+Z"},
                ],
            },
            "Solver": {
                "Order": order, "Device": "CPU",
                "Driven": {"Samples": [{"Type": "Point", "Freq": list(GHZ)}]},
                "Linear": {"Type": "Default", "KSPType": "GMRES", "Tol": 1e-8, "MaxIts": 500},
            },
        }  # fmt: skip
        (Path(folder) / "case.json").write_text(json.dumps(config))
        cores = os.environ.get("AUDIT_THREADS", "4")
        run = subprocess.run(
            ["palace", "-np", cores, "case.json"], cwd=folder, capture_output=True, text=True
        )
        table = Path(folder) / "out/port-S.csv"
        if run.returncode or not table.exists():
            raise RuntimeError(run.stdout[-2500:] + run.stderr[-1500:])
        with table.open() as f:
            rows = [[c.strip() for c in row] for row in csv.reader(f)]
    head, body = rows[0], [[float(v) for v in row] for row in rows[1:]]
    pick = [next(i for i, h in enumerate(head) if h.startswith(f"|S[{k}][1]|")) for k in (1, 2)]
    return {"elements": elements, "s": [[row[i] for i in pick] for row in body]}


def fdtd(shape, stack, pitch):
    from .fdtd import Case, db20

    ports, contours, vias, length = shape
    height, dk, _, thick = stack
    ends = boxes(ports, length)
    x = [p[0] for _, ring in contours for p in ring]
    case = Case(0.0, 5.8e9, "PEC", end=1e-8)

    def lines(low, high, inner):
        """Even steps where the copper is, wider ones outside."""
        fixed = sorted({low, high, *inner})
        out = [
            np.linspace(a, b, max(1, int(np.ceil((b - a) / pitch))) + 1)
            for a, b in zip(fixed, fixed[1:])
        ]
        return np.concatenate(out)

    edges = [v for a, b, _ in ends for v in (a, b)]
    outer = np.arange(0.3, SIDE + 0.01, 0.2)
    ends_out = np.arange(0.3, END + 0.01, 0.3)
    above = np.geomspace(0.06, TOP - height - thick, 14)
    case.mesh(
        x=np.r_[min(x) - outer, lines(min(x), max(x), edges), max(x) + outer],
        y=np.r_[-ends_out, lines(0, length, []), length + ends_out],
        z=np.r_[np.linspace(0, height, 6), height + thick, height + thick + above],
    )
    grid = {a: case.grid.GetLines(a) for a in "xyz"}
    board = case.csx.AddMaterial("fr4", epsilon=dk)
    board.AddBox([grid["x"][0], grid["y"][0], 0], [grid["x"][-1], grid["y"][-1], height])
    slot = case.csx.AddMaterial("slot", epsilon=1.0)
    for is_air, ring in contours:
        kind, rank = (slot, 4) if is_air else (case.metal, 3)
        kind.AddLinPoly(np.array(ring).T, "z", height, thick, priority=rank)
    for a, b, r in vias:
        case.metal.AddCylinder([a, b, 0], [a, b, height + thick], r, priority=5)
    for i, (a, b, y) in enumerate(ends):
        case.port([a, y, 0], [b, y, height], "z", i == 0)
    s = case.run([f * 1e9 for f in GHZ])
    return {"cells": case.cells, "s": [[float(v) for v in db20(s[:, k])] for k in range(len(GHZ))]}


def main():
    geometry = json.loads((ROOT / "build/audit/geometry.json").read_text())
    limits = load("limits.yaml")
    quality = limits["solver_quality"]
    stack = Copper(geometry).dielectric()
    shape = launch(geometry)
    fem = [palace(shape, stack, size) for size in (0.30, 0.20)]
    with ThreadPoolExecutor(1) as pool:
        yee = list(pool.map(lambda p: fdtd(shape, stack, p), (0.066, 0.046)))
    results = []

    def add(name, margin, text, unit="dB", **data):
        results.append(
            Result(
                f"critical/{name}",
                "cross-check",
                judge(margin),
                "SIMULATED",
                text,
                margin,
                unit,
                data,
            )
        )

    last = len(GHZ) - 1
    a, b = fem[-1]["s"][last], yee[-1]["s"][last]
    most = limits["s_parameters"]["feed_s11_db"]["max"]
    worst = max(a[0], b[0])
    text = f"J3 pad at 1090 MHz: S11 {a[0]:.2f} dB in Palace, {b[0]:.2f} dB in openEMS"
    add("J3-s11", most - worst, text, palace=fem, openems=yee)
    step = quality["mesh_change_s21_db"]["max"]
    for name, runs in (("Palace", fem), ("openEMS", yee)):
        moved = max(abs(p[1] - q[1]) for p, q in zip(runs[0]["s"], runs[1]["s"]))
        add(f"mesh/{name}", step - moved, f"{name}: S21 moves {moved:.3f} dB between two meshes")
    apart = max(abs(p[1] - q[1]) for p, q in zip(fem[-1]["s"], yee[-1]["s"]))
    known = quality["known_answer_db"]["max"]
    add("agreement", known - apart, f"Palace and openEMS differ by {apart:.3f} dB in S21")
    power = max(sum(10 ** (v / 10) for v in row) for run in (*fem, *yee) for row in run["s"])
    add(
        "passive",
        quality["passive_power_sum"]["max"] - power,
        f"Power out is {power:.5f} of power in",
        "",
    )
    save("critical", structure_hash(geometry, "ANT2"), results)


if __name__ == "__main__":
    main()
