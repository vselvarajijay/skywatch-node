"""Temperature with gmsh and Elmer, and voltage drop on the 3.2 V rail.

    python3 -m rfaudit.sim_thermal [--fine]

The board is one slab whose in-plane conductivity comes from its copper area. Air is a heat
transfer coefficient, not a flow model. With --fine the closed case and still air inside are added.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import meshio
import numpy as np

from .common import AUDIT, ROOT, Result, judge, load, save
from .layout_rules import Copper
from .run import structure

sys.path[:0] = [str(ROOT / "scripts")]
COPPER, FR4, AIR, PLASTIC = 385.0, 0.3, 0.026, 0.2  # W/m/K. PLASTIC is ASSUMED for a print
VOLTS = 3.2573  # highest rail voltage, sim_circuits.py
# Watts as heat. Peak datasheet currents held for ever, less nothing for radiated power.
HEAT = {
    "U40": (VOLTS * 0.202, "S3 BLE transmit at 9 dBm, table 6-5, held continuously"),
    "U41": (VOLTS * 0.113, "C5 Wi-Fi receive, table 6-5"),
    "U24": (
        VOLTS * 0.019,
        "docs/rev-d/rail-study.md, 19 mA sizing figure in scripts/rail_copper.py",
    ),
    "U46": (3.3 * 0.03852, "PSA4-5043+ expanded data"),
    "U4": (3.3 * 0.03852, "PSA4-5043+ expanded data"),
    "U6": (5 * 0.035, "MAR-6SM+ bias, ASSUMED 35 mA from 5 V including its resistor"),
    "U43": (0.15 / 0.85 * VOLTS * 0.334, "ASSUMED 85 % efficiency at the sum of the loads"),
    "U3": ((5 - 3.3) * 0.12, "ASSUMED 120 mA through the voice receiver's regulator"),
    "U47": ((5 - 3.3) * 0.03852, "The aircraft amplifier's current"),
}
SIZE = {"U40": (18, 25.5), "U41": (18, 25.5), "U24": (17, 27)}  # others are 3 x 3 mm
# Heat crosses the board 200 times worse than along it, so cells are this much flatter
STRETCH = 5
FILM = 10.0  # W/m2/K, still air with radiation, ASSUMED


def conductivity(geometry):
    """In-plane and through-board conductivity of the copper and FR4 stack."""
    copper, stack = Copper(geometry), geometry["stackup"]
    (x0, y0), (x1, y1) = geometry["bounds"]
    area, total, plane, series = (x1 - x0) * (y1 - y0), 0, 0, 0
    for name, _, thickness, _, _ in stack:
        if not thickness or "Mask" in name:
            continue
        cover = 0
        if name.endswith(".Cu"):
            nets = {n for la, n, _ in geometry["planes"] if la == name}
            cover = min(sum(copper.plane(name, n).area for n in nets) / area, 1)
        k = cover * COPPER + (1 - cover) * FR4
        plane += k * thickness
        series += thickness / (FR4 if cover < 0.5 else COPPER)
        total += thickness
    return plane / total, total / series, total


def case_file(blocks, k_plane, k_through, ambient, film, air):
    text = ['Header\n  Mesh DB "." "board"\nEnd']
    text.append("Simulation\n  Simulation Type = Steady\n  Steady State Max Iterations = 1\nEnd")
    text.append(f"""Body 1
  Equation = 1
  Material = 1
End
Material 1
  Density = 1
  Heat Conductivity(3,3) = {k_plane} 0 0 0 {k_plane} 0 0 0 {k_through}
End
Material 2
  Density = 1
  Heat Conductivity = 20
End
Material 3
  Density = 1
  Heat Conductivity = {AIR * 3}
End
Material 4
  Density = 1
  Heat Conductivity = {PLASTIC}
End""")
    for i, (_, watts, volume) in enumerate(blocks, 1):
        text.append(f"""Body {i + 1}
  Equation = 1
  Material = 2
  Body Force = {i}
End
Body Force {i}
  Heat Source = {watts / volume}
End""")
    n = len(blocks) + 2
    if air:
        text.append(f"Body {n}\n  Equation = 1\n  Material = 3\nEnd")
        text.append(f"Body {n + 1}\n  Equation = 1\n  Material = 4\nEnd")
    text.append(f"""Equation 1
  Active Solvers(2) = 1 2
End
Solver 1
  Equation = Heat Equation
  Procedure = "HeatSolve" "HeatSolver"
  Variable = Temperature
  Linear System Solver = Iterative
  Linear System Iterative Method = BiCGStab
  Linear System Preconditioning = ILU1
  Linear System Max Iterations = 5000
  Linear System Convergence Tolerance = 1e-9
End
Solver 2
  Exec Solver = After All
  Equation = Output
  Procedure = "ResultOutputSolve" "ResultOutputSolver"
  Output File Name = "out"
  Vtu Format = Logical True
  Ascii Output = Logical True
  Save Geometry Ids = Logical True
End
Boundary Condition 1
  Target Boundaries(1) = 1
  Heat Transfer Coefficient = {film}
  External Temperature = {ambient}
End""")
    return "\n".join(text) + "\n"


def temperatures(geometry, size, closed, ambient, film=FILM):
    """{part: hottest temperature}, the air's mean, and heat out divided by heat in."""
    import gmsh

    (x0, y0), (x1, y1) = geometry["bounds"]
    k_plane, k_through, thick = conductivity(geometry)
    blocks = []
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    occ = gmsh.model.occ

    def add_box(x, y, z, width, depth, height):
        return occ.addBox(x, y, z * STRETCH, width, depth, height * STRETCH)

    board = add_box(x0, y0, 0, x1 - x0, y1 - y0, thick)
    solids = []
    for ref, (watts, _) in HEAT.items():
        w, d = SIZE.get(ref, (3, 3))
        x, y, turn, _ = geometry["parts"][ref]
        w, d = (d, w) if round(turn) % 180 == 90 else (w, d)
        a, b = max(x - w / 2, x0), max(y - d / 2, y0)
        c, e = min(x + w / 2, x1), min(y + d / 2, y1)
        solids.append(add_box(a, b, thick, c - a, e - b, 1.5))
        blocks.append((ref, watts, (c - a) * (e - b) * 1.5e-9))
    volumes = [(3, board), *((3, s) for s in solids)]
    if closed:
        # scripts/case.py: 1.8 mm around the board, 4.5 mm below, 8 mm above, 2 mm walls
        inner = add_box(x0 - 1.8, y0 - 1.8, -4.5, x1 - x0 + 3.6, y1 - y0 + 9.8, thick + 12.5)
        outer = add_box(x0 - 3.8, y0 - 3.8, -6.5, x1 - x0 + 7.6, y1 - y0 + 13.8, thick + 16.5)
        volumes += [(3, inner), (3, outer)]
    _, made = occ.fragment(volumes, [])
    occ.synchronize()
    # Smaller volumes come first, so each piece belongs to the first shape that made it.
    taken, groups = set(), []
    for piece in made[: len(volumes)]:
        own = [t for _, t in piece if t not in taken]
        taken |= set(own)
        groups.append(own)
    for i, tags in enumerate(groups, 1):
        gmsh.model.addPhysicalGroup(3, tags, i)
    skin = gmsh.model.getBoundary([(3, t) for g in groups for t in g], oriented=False)
    gmsh.model.addPhysicalGroup(2, [t for _, t in skin], 1)
    # The small chips are the hot spots, so cells are 6 times smaller in and around them
    field, near = gmsh.model.mesh.field, []
    for ref in HEAT:
        if ref not in SIZE:
            x, y, *_ = geometry["parts"][ref]
            near.append(field.add("Box"))
            for key, value in {
                "XMin": x - 1.5, "XMax": x + 1.5, "YMin": y - 1.5, "YMax": y + 1.5,
                "ZMin": 0, "ZMax": (thick + 1.5) * STRETCH,
                "VIn": size / 6, "VOut": size, "Thickness": 4,
            }.items():  # fmt: skip
                field.setNumber(near[-1], key, value)
    smallest = field.add("Min")
    field.setNumbers(smallest, "FieldsList", near)
    field.setAsBackgroundMesh(smallest)
    for option in ("ExtendFromBoundary", "FromPoints", "FromCurvature"):
        gmsh.option.setNumber(f"Mesh.MeshSize{option}", 0)
    gmsh.option.setNumber("Mesh.MeshSizeMax", size)
    gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
    gmsh.model.mesh.generate(3)
    gmsh.model.mesh.setOrder(2)
    with tempfile.TemporaryDirectory() as folder:
        gmsh.write(f"{folder}/board.msh")
        gmsh.finalize()
        text = case_file(blocks, k_plane, k_through, ambient, film, closed)
        (Path(folder) / "case.sif").write_text(text)
        scale = ["-scale", "0.001", "0.001", str(0.001 / STRETCH)]
        for command in (
            ["ElmerGrid", "14", "2", "board.msh", "-autoclean", *scale],
            ["ElmerSolver", "case.sif"],
        ):
            run = subprocess.run(command, cwd=folder, capture_output=True, text=True)
            if run.returncode or "ERROR" in run.stdout:
                raise RuntimeError(run.stdout[-1500:] + run.stderr[-500:])
        result = meshio.read(next(Path(folder).rglob("*.vtu")))
    kelvin = result.point_data["temperature"].ravel()
    hottest, out, seen = {}, 0.0, set()
    for block, ids in zip(result.cells, result.cell_data["GeometryIds"]):
        ids = np.ravel(ids).astype(int)
        if block.type == "tetra10":
            for i, name in enumerate(["board", *(b[0] for b in blocks), "air", "case"], 1):
                nodes = block.data[ids == i]
                if len(nodes):
                    hottest[name] = float(kelvin[nodes].max())
                    if name == "air":
                        p = result.points[nodes[:, :4]]
                        size = np.abs(np.linalg.det(p[:, 1:] - p[:, :1]))
                        # Exact for second-order cells
                        middle = kelvin[nodes] @ np.r_[[-1 / 20] * 4, [1 / 5] * 6]
                        mean = (middle * size).sum() / size.sum()
                        hottest["air mean"] = float(mean)
        elif block.type == "triangle6":
            p = result.points[block.data[:, :3]]
            area = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
            out += float((area * film * (kelvin[block.data[:, 3:]].mean(axis=1) - ambient)).sum())
            seen |= set(ids)
    return hottest, out / sum(b[1] for b in blocks), len(kelvin)


def rail_drop(geometry, pitch):
    """Fraction of a volt lost from the converter's sense point to each load at sizing currents."""
    import rail_copper as rail

    copper = [
        (n, "copper" if n.endswith(".Cu") else k, t, e) for n, k, t, e, _ in geometry["stackup"]
    ]
    copper = [row for row in copper if row[2] and "Mask" not in row[0]]
    data = {
        "stack": copper,
        "pads": {
            name: ps for la, n, name, _, ps in geometry["pads"] if la == "F.Cu" and n == "+3V3"
        },
        "zones": [(n, la, ps) for la, n, ps in geometry["planes"]],
        "tracks": [(n, la, a, b, w) for la, n, a, b, w in geometry["tracks"]],
        "vias": [(p, d, h) for n, p, d, h in geometry["vias"] if n == "+3V3"],
    }
    heights, depth, thick = {}, 0.0, {}
    for name, kind, t, _ in copper:
        if kind == "copper":
            heights[name], thick[name] = depth + t / 2, t
        depth += t
    ohms = rail.drops((data, thick, heights), pitch)  # mohm, loads by load
    return dict(zip(("U40", "U41", "U24"), (ohms @ rail.LOADS).round(3)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fine", action="store_true", help="closed case and still air, tier 3")
    args = parser.parse_args()
    geometry = json.loads((ROOT / "build/audit/geometry.json").read_text())
    limits = load("limits.yaml")
    rules, quality = limits["power_and_thermal"], limits["solver_quality"]
    outside = rules["outside_ambient_c"]["assume"]
    runs = [
        temperatures(geometry, s, args.fine, outside)
        for s in ((3.0, 2.3) if args.fine else (3.0, 2.2))
    ]
    (rough, _, _), (hot, balance, nodes) = runs
    results, kind = [], "fine" if args.fine else "coarse"

    def add(name, status, margin, text, unit="K", label="SIMULATED", **data):
        results.append(
            Result(f"thermal/{kind}/{name}", "thermal", status, label, text, margin, unit, data)
        )

    error = abs(balance - 1) * 100
    allowed = quality["mesh_change_pct"]["max"]
    add(
        "balance",
        judge(allowed - error),
        allowed - error,
        f"Heat out is {balance:.4f} of heat in",
        "%",
    )
    rise = {k: (hot[k] - outside, rough[k] - outside) for k in hot}
    moved = max(abs(a / b - 1) * 100 for a, b in rise.values())
    text = f"Temperature rise moves {moved:.2f} % between the two meshes ({nodes} nodes)"
    add("mesh", judge(allowed - moved), allowed - moved, text, "%")
    where = "air mean" if args.fine else "U40"
    limit = rules["u40_ambient_c"]["max"]
    text = (
        f"{'Air in the closed case' if args.fine else 'U40, open board'}: {hot[where]:.0f} C at "
        f"{outside} C outside with peak heat held on. U40 is rated for {limit} C around it"
    )
    margin = limit - hot[where]
    status = judge(margin, assumed=True, best=limit - 25 - (hot[where] - outside) / 2)
    add("U40-ambient", status if args.fine else "INFO", margin, text, "K", "ASSUMED", hottest=hot)
    if not args.fine:
        fine, rough = rail_drop(geometry, 0.1), rail_drop(geometry, 0.14)
        worst = max(fine.values())
        esp = json.loads((AUDIT / "results/circuits.json").read_text())["results"]
        low = next(r["margin"] for r in esp if r["id"] == "circuits/rail/ESP32")
        margin = low - worst / 1000
        text = f"Lowest rail voltage less {worst:.1f} mV of copper drop, against the ESP32's 3.0 V"
        add("rail-drop", judge(margin), margin, text, "V", drop_mv=fine, coarse_mv=rough)
    save("thermal_fine" if args.fine else "thermal", structure(geometry, "all_copper"), results)


if __name__ == "__main__":
    main()
