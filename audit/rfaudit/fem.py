"""Flat conductors in open space, solved with Palace (finite elements). Lengths in mm, GHz.

Runs in the skywatch-audit-palace image. Metal is perfect and has no thickness. The outer box
absorbs, but not perfectly: two dipoles came out up to 0.4 dB off with it 1 to 2 wavelengths away.
So use this for differences between two runs on one mesh, not for absolute coupling.
"""

import csv
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ORDER = 3  # cubic elements. Quadratic ones need cells a third the size for the same answer
GROWTH = 2.5  # cells grow to `wide` over this many times `wide`


def rectangle(x0, y0, x1, y1, z):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


def bounds(points):
    low, high = np.min(points, axis=0), np.max(points, axis=0)
    return [float(v) for v in (*low, *high)]


def build(path, blocks, sheets, ports, sizes, wide, margin):
    """Write the mesh. Return the number of tetrahedra."""
    import gmsh

    corners = [p for ring in [*sheets, *(p[0] for p in ports.values())] for p in ring]
    corners += [c for box, _ in blocks for c in (box[:3], box[3:])]
    x0, y0, z0, x1, y1, z1 = bounds(corners)
    gmsh.initialize()
    try:
        for option, value in {
            "General.Terminal": 0,
            "Mesh.MeshSizeExtendFromBoundary": 0,
            "Mesh.MeshSizeFromPoints": 0,
            "Mesh.MeshSizeFromCurvature": 0,
            "Mesh.MeshSizeMax": wide,
            "Mesh.Algorithm3D": 10,
            "Mesh.MshFileVersion": 2.2,
        }.items():
            gmsh.option.setNumber(option, value)
        occ, mesh = gmsh.model.occ, gmsh.model.mesh

        def solid(a, b, c, d, e, f):
            return 3, occ.addBox(a, b, c, d - a, e - b, f - c)

        def face(ring):
            points = [occ.addPoint(*p) for p in ring]
            lines = [occ.addLine(a, b) for a, b in zip(points, points[1:] + points[:1])]
            return 2, occ.addPlaneSurface([occ.addCurveLoop(lines)])

        m = margin
        solids = [solid(x0 - m, y0 - m, z0 - m, x1 + m, y1 + m, z1 + m)]
        solids += [solid(*box) for box, _ in blocks]
        faces = [face(ring) for ring in [*sheets, *(p[0] for p in ports.values())]]
        _, made = occ.fragment(solids, faces)
        occ.synchronize()
        owner = {t: i for i, pieces in enumerate(made[: len(solids)]) for _, t in pieces}
        made = [{t for _, t in pieces} for pieces in made[len(solids) :]]
        gaps = made[len(sheets) :]
        metal = set().union(*made[: len(sheets)]) - set().union(*gaps)
        skin = gmsh.model.getBoundary([(3, t) for t in owner], combined=True, oriented=False)
        for i in range(len(solids)):
            gmsh.model.addPhysicalGroup(3, [t for t, o in owner.items() if o == i], 1 + i)
        gmsh.model.addPhysicalGroup(2, sorted(metal), 101)
        gmsh.model.addPhysicalGroup(2, sorted({t for _, t in skin} - metal), 102)
        for i, tags in enumerate(gaps):
            gmsh.model.addPhysicalGroup(2, sorted(tags), 201 + i)
        fields = []
        for (a, b, c, d, e, f), size in sizes:
            fields.append(mesh.field.add("Box"))
            for key, value in {
                "XMin": a, "YMin": b, "ZMin": c, "XMax": d, "YMax": e, "ZMax": f,
                "VIn": size, "VOut": wide, "Thickness": GROWTH * wide,
            }.items():  # fmt: skip
                mesh.field.setNumber(fields[-1], key, value)
        smallest = mesh.field.add("Min")
        mesh.field.setNumbers(smallest, "FieldsList", fields)
        mesh.field.setAsBackgroundMesh(smallest)
        mesh.generate(3)
        gmsh.write(str(path))
        return sum(len(t) for t in mesh.getElements(3)[1])
    finally:
        gmsh.finalize()


def solve(ghz, blocks, sheets, ports, drives, sizes, wide, margin, order=ORDER):
    """S[receiving port, driven port] at each frequency, and the number of tetrahedra.

    blocks: [((x0, y0, z0, x1, y1, z1), permittivity)], a later one wins where two overlap.
    sheets: outlines of flat metal. ports: {name: (outline, direction)}, 50 ohm each.
    sizes: [((x0, y0, z0, x1, y1, z1), cell size)] near the parts that need small cells.
    """
    names = list(ports)
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        cells = build(folder / "case.msh", blocks, sheets, ports, sizes, wide, margin)
        config = {
            "Problem": {"Type": "Driven", "Verbose": 1, "Output": "out"},
            "Model": {"Mesh": "case.msh", "L0": 1e-3},
            "Domains": {"Materials": [
                {"Attributes": [1 + i], "Permeability": 1.0, "Permittivity": dk, "LossTan": 0.0}
                for i, dk in enumerate([1.0, *(dk for _, dk in blocks)])
            ]},
            "Boundaries": {
                "PEC": {"Attributes": [101]},
                "Absorbing": {"Attributes": [102], "Order": 2},
                "LumpedPort": [
                    {"Index": 1 + i, "R": 50.0, "Attributes": [201 + i], "Direction": ports[n][1]}
                    | ({"Excitation": 1 + i} if n in drives else {})
                    for i, n in enumerate(names)
                ],
            },
            "Solver": {
                "Order": order, "Device": "CPU", "PartialAssemblyOrder": 100,
                "Driven": {"Samples": [{"Type": "Point", "Freq": list(ghz)}]},
                # An exact coarse solve: 15 steps instead of 120
                "Linear": {
                    "Type": "SuperLU", "ComplexCoarseSolve": True, "KSPType": "GMRES",
                    "Tol": 1e-10, "MaxIts": 200, "EstimatorTol": 0.9,
                },
            },
        }  # fmt: skip
        (folder / "case.json").write_text(json.dumps(config))
        cores = os.environ.get("AUDIT_THREADS", "4")
        run = subprocess.run(
            ["palace", "-np", cores, "case.json"], cwd=folder, capture_output=True, text=True
        )
        table = folder / "out/port-S.csv"
        if run.returncode or not table.exists() or "did not converge" in run.stdout:
            raise RuntimeError(run.stdout[-2500:] + run.stderr[-1500:])
        with table.open() as f:
            head, *rows = [[c.strip() for c in row] for row in csv.reader(f)]
    values, s = np.array(rows, float), {}
    for i, a in enumerate(names):
        for d in drives:
            k = next(
                k for k, h in enumerate(head) if h.startswith(f"|S[{i + 1}][{names.index(d) + 1}]|")
            )
            s[a, d] = 10 ** (values[:, k] / 20) * np.exp(1j * np.radians(values[:, k + 1]))
    return s, cells
