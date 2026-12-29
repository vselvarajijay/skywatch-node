"""Check each solver against an answer known from theory, on three meshes where it has a mesh.

python3 -m rfaudit.solvers openems-line openems-dipoles fasthenry fastercap ngspice elmer
python3 -m rfaudit.solvers mom-dipoles mom-trace
"""

import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from .common import AUDIT, load, method

EPS0, MU0, C0 = 8.8541878128e-12, 4e-7 * math.pi, 299792458


def db20(x):
    return 20 * np.log10(np.abs(x))


def hammerstad(w, h, er):
    """Impedance of a thin microstrip. Hammerstad and Jensen, 1980, good to 0.2 %."""

    def air(u):
        f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
        return 376.73 / 2 / math.pi * math.log(f / u + math.sqrt(1 + (2 / u) ** 2))

    u = w / h
    a = 1 + math.log((u**4 + (u / 52) ** 2) / (u**4 + 0.432)) / 49
    a += math.log(1 + (u / 18.1) ** 3) / 18.7
    b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    e = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)
    return air(u) / math.sqrt(e), e


def openems_line():
    """A 0.34 mm microstrip on the board's own prepreg, impedance from two lengths of line."""
    from .fdtd import Case, graded

    w, h, er, f = 0.33, 0.1855, 4.74, 2.44e9
    expected, _ = hammerstad(w, h, er)
    rows = []
    for level, n in enumerate((6, 9, 13)):
        case = Case(f, 1.5e9, ["PML_8", "PML_8", "PEC", "PEC", "PEC", "PEC"], end=1e-5)
        third = w / n / 3
        edges = [-w / 2 - third, -w / 2 + 2 * third, 0, w / 2 - 2 * third, w / 2 + third]
        case.mesh(
            x=np.arange(-14, 14.01, 0.25),
            y=graded(edges, w / n, 0.5, -3, 3),
            z=np.r_[np.linspace(0, h, n), graded([h], h / (n - 1), 0.5, h, 3)],
        )
        board = case.csx.AddMaterial("fr4", epsilon=er)
        board.AddBox([-14, -3, 0], [14, 3, h])
        kw = dict(priority=10)
        a = case.fdtd.AddMSLPort(
            1,
            case.metal,
            [-14, -w / 2, h],
            [0, w / 2, 0],
            "x",
            "z",
            excite=-1,
            FeedShift=3,
            MeasPlaneShift=8,
            **kw,
        )
        b = case.fdtd.AddMSLPort(
            2, case.metal, [14, -w / 2, h], [0, w / 2, 0], "x", "z", MeasPlaneShift=8, **kw
        )  # fmt: skip
        case.ports = [a, b]
        case.run([f], reference=None)  # 50 here would only return 50
        z = float(np.real(a.Z_ref[0]))
        rows.append({"mesh": level + 1, "cells": case.cells, "value": z})
    return {"quantity": "microstrip impedance, ohm", "expected": expected, "rows": rows}


def dipole_mutual(distance, half=0.25):
    """Mutual impedance of two thin parallel half-wave dipoles, by the induced EMF method."""
    k = 2 * math.pi
    z = np.linspace(-half, half, 20001)
    r1, r2 = np.hypot(distance, z - half), np.hypot(distance, z + half)
    field = np.exp(-1j * k * r1) / r1 + np.exp(-1j * k * r2) / r2
    return 29.98j * np.trapezoid(field * np.sin(k * (half - np.abs(z))), z)


def openems_dipoles():
    """Power coupled between matched half-wave dipoles half a wavelength apart."""
    from .fdtd import Case, graded

    f = 2.44e9
    wave = C0 / f * 1e3
    z21 = dipole_mutual(0.5)
    # Maximum available coupling of two equal antennas with these impedances
    z11 = 73.1 + 42.5j
    expected = 10 * math.log10(available(np.array([[z11, z21], [z21, z11]])))
    rows = []
    for level, step in enumerate((3.0, 2.0, 1.35)):
        s = np.zeros((2, 2), complex)
        for drive in (0, 1):
            case = Case(f, 0.8e9, end=1e-5)
            half, gap = wave / 4 * 0.95, step / 2
            xs = (-wave / 4, wave / 4)
            wire = 0.4
            spots = [v for x in xs for v in (x - wire / 2, x + wire / 2)]
            reach = wave * 0.55
            case.mesh(
                x=graded(spots, step / 2, 7, -reach - 31, reach + 31),
                y=graded([-wire / 2, wire / 2], step / 2, 7, -reach, reach),
                z=graded([-half, -gap, 0, gap, half], step / 2, 7, -half - reach, half + reach),
            )
            for i, x in enumerate(xs):
                for a, b in ((-half, -gap), (gap, half)):
                    case.metal.AddBox(
                        [x - wire / 2, -wire / 2, a], [x + wire / 2, wire / 2, b], priority=10
                    )
                case.port(
                    [x - wire / 2, -wire / 2, -gap], [x + wire / 2, wire / 2, gap], "z", i == drive
                )
            s[:, drive] = case.run([f])[:, 0]
        rows.append({"mesh": level + 1, "cells": case.cells, "value": coupling_db(s)})
    return {"quantity": "dipole coupling, dB", "expected": expected, "rows": rows, "db": True}


def mom_dipoles():
    """The same two dipoles as 0.4 mm strips, by the method of moments."""
    from .mom import Metal, s_matrix, spread

    f = 2.44
    wave = C0 / f / 1e6
    z21, z11 = dipole_mutual(0.5), 73.1 + 42.5j
    expected = 10 * math.log10(available(np.array([[z11, z21], [z21, z11]])))
    half, w, rows = wave / 4 * 0.95, 0.2, []
    sheets = [(x - w, -half, x + w, half) for x in (-wave / 4, wave / 4)]
    gaps = {name: (a, c, 0) for name, (a, _, c, _) in zip("ab", sheets)}
    for level, (size, edge) in enumerate(((6, 0.2), (4, 0.1), (3, 0.05))):
        x = np.concatenate([spread([a, c], w, edge) for a, _, c, _ in sheets])
        board = Metal(sheets, gaps, x, spread([-half, 0, half], size, size / 8))
        value = coupling_db(s_matrix(board.solve(f)[0]))
        rows.append({"mesh": level + 1, "cells": len(board.low), "value": value})
    return {"quantity": "dipole coupling, dB", "expected": expected, "rows": rows, "db": True}


def mom_trace():
    """A 10 mm trace over a small ground sheet to a 70 mm wire, the way sim_noise.py does it.

    openEMS solves the same metal with the trace itself in its mesh, so the two share nothing.
    """
    from .fdtd import Case, graded
    from .mom import Metal, spread
    from .sim_noise import pickup

    f, h, dk = 1.0, 0.1855, 4.74
    ground, wire = (-20, 0, 20, 30), (-0.5, -71, 0.5, -1)
    gap, trace = (-0.5, -1, 0.5, 0), (-5, 14.85, 5, 15.15)
    rows = []
    for level, (size, edge) in enumerate(((6, 0.4), (4.5, 0.25), (3, 0.15))):
        x, y = spread([-20, -0.5, 0.5, 20], size, edge), spread([-71, -1, -0.5, 0, 30], size, edge)
        board = Metal([ground, wire, gap], {"wire": (-0.5, 0.5, -0.5)}, x, y)
        value = float(db20(pickup(board, board.solve(f), f, trace, h, dk))[0])
        rows.append({"mesh": level + 1, "cells": len(board.low), "value": value})
    other = []
    for n in (4, 6):  # cells under the trace
        case, cell = Case(1.1e9, 0.7e9, end=1e-6, steps=2_000_000), h / n

        def edges(low, high, d=cell / 3):
            return [low - d, low + 2 * d, high - 2 * d, high + d]

        case.mesh(
            x=graded([-5, *edges(-5, 5)[2:], *edges(-0.5, 0.5, 0.15), *edges(-20, 20, 0.2)],
                     3 * cell, 9, -130, 130),
            y=graded([*edges(14.85, 15.15), 15, -71.15, -70.7, -1, 0, *edges(0, 30, 0.2)[2:]],
                     cell, 9, -190, 150),
            z=graded(np.linspace(0, h, n + 1), cell, 9, -110, 110),
        )  # fmt: skip
        case.csx.AddMaterial("fr4", epsilon=dk).AddBox([-20, 0, 0], [20, 30, h])
        for (x0, y0, x1, y1), z in ((ground, 0), (wire, 0), (trace, h)):
            case.metal.AddBox([x0, y0, z], [x1, y1, z], priority=10)
        case.port([-5, 14.85, 0], [-5, 15.15, h], "z", True)
        case.port([-0.5, -1, 0], [0.5, 0, 0], "y", False)
        value = float(db20(case.run([f * 1e9])[1, 0]))
        other.append({"cells": case.cells, "value": value})
    return {
        "quantity": "trace to antenna against openEMS, dB", "expected": other[-1]["value"],
        "rows": rows, "db": True, "openems": other,
    }  # fmt: skip


def available(z):
    """Maximum available gain of a passive reciprocal two-port, from its Z matrix."""
    product = z[0, 1] * z[1, 0]
    k = (2 * z[0, 0].real * z[1, 1].real - product.real) / abs(product)
    return k - math.sqrt(k * k - 1)


def coupling_db(s):
    """Coupling between two antennas once each is matched, from their S matrix."""
    d = s[0, 0] * s[1, 1] - s[0, 1] * s[1, 0]
    k = 1 - abs(s[0, 0]) ** 2 - abs(s[1, 1]) ** 2 + abs(d) ** 2
    k /= 2 * abs(s[0, 1] * s[1, 0])
    return 10 * math.log10(max(k - math.sqrt(max(k * k - 1, 0)), 1e-30))


def fasthenry():
    """A straight 20 mm copper bar, 0.6 x 0.035 mm, against Ruehli's partial inductance."""
    length, w, t = 20.0, 0.6, 0.035
    # Partial inductance of a thin bar at low frequency. Terman, with the end correction.
    u = 2 * length / (w + t)
    expected = 0.2 * length * (math.log(u) + 0.5 + 0.2235 * (w + t) / length)
    rows = []
    for level, (nw, nh) in enumerate(((1, 1), (5, 1), (11, 3))):
        text = f""".Units mm
.Default sigma=5.8e4
N1 x=0 y=0 z=0
N2 x={length} y=0 z=0
E1 N1 N2 w={w} h={t} nwinc={nw} nhinc={nh}
.external N1 N2
.freq fmin=1e3 fmax=1e3 ndec=1
.end
"""
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "bar.inp").write_text("* bar\n" + text)
            run = subprocess.run(
                ["fasthenry", "bar.inp"], cwd=folder, capture_output=True, text=True
            )
            if "All impedance matrices dumped" not in run.stdout:  # its exit code is random
                raise RuntimeError(run.stdout[-800:])
            matrix = (Path(folder) / "Zc.mat").read_text()
        reactance = float(re.findall(r"([-+\d.e]+)j", matrix)[-1])
        rows.append({"mesh": level + 1, "value": reactance / 2 / math.pi / 1e3 * 1e9})
    return {"quantity": "bar inductance, nH", "expected": expected, "rows": rows}


def fastercap():
    """An isolated 1 mm sphere holds 4 pi eps0 r."""
    r = 1e-3
    rows = []
    for level, n in enumerate((6, 10, 16)):
        t = np.linspace(0, math.pi, n + 1)
        p = np.linspace(0, 2 * math.pi, 2 * n + 1)

        def at(a, b):
            return (
                f"{r * math.sin(a) * math.cos(b)} {r * math.sin(a) * math.sin(b)} {r * math.cos(a)}"
            )

        lines = ["0 sphere"]
        for a, b in zip(t, t[1:]):
            for c, d in zip(p, p[1:]):
                points = [at(a, c), at(b, c), at(b, d), at(a, d)]
                points = list(dict.fromkeys(points)) if a == 0 or b == t[-1] else points
                if a == 0:
                    points = [at(0, 0), at(b, c), at(b, d)]
                elif b == t[-1]:
                    points = [at(a, c), at(math.pi, 0), at(a, d)]
                lines.append(f"{'T' if len(points) == 3 else 'Q'} ball {' '.join(points)}")
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "ball.qui").write_text("\n".join(lines) + "\n")
            (Path(folder) / "ball.lst").write_text("* ball\nC ball.qui 1.0 0 0 0\n")
            run = subprocess.run(
                ["FasterCap", "-b", "ball.lst", "-a0.005"],
                cwd=folder,
                capture_output=True,
                text=True,
            )
        if run.returncode:
            raise RuntimeError(run.stdout[-800:] + run.stderr[-800:])
        value = float(re.findall(r"g\d+_ball\s+([-\d.e+]+)", run.stdout)[-1])
        rows.append({"mesh": level + 1, "value": value * 1e12})
    return {
        "quantity": "sphere capacitance, pF",
        "expected": 4e12 * math.pi * EPS0 * r,
        "rows": rows,
    }


def ngspice():
    """A third-order 50 ohm Butterworth low-pass filter loses 3.01 dB at its corner."""
    f = 128e6
    w = 2 * math.pi * f
    c, el = 1 / (50 * w), 2 * 50 / w
    deck = f"""butterworth
V1 a 0 AC 2
R1 a b 50
C1 b 0 {c}
L1 b d {el}
C2 d 0 {c}
R2 d 0 50
.ac lin 1 {f} {f}
.control
run
print vdb(d)
.endc
.end
"""
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "f.cir").write_text(deck)
        out = subprocess.run(
            ["ngspice", "-b", "f.cir"], cwd=folder, capture_output=True, text=True, check=True
        ).stdout
    value = float(re.search(r"vdb\(d\) = ([-\d.e+]+)", out)[1])
    rows = [{"mesh": 0, "value": value}]
    return {"quantity": "filter loss at corner, dB", "expected": -3.0103, "rows": rows, "db": True}


def elmer():
    """A 1.44 mm FR4 plate with 1 W through 1 cm2: temperature step = P d / (k A)."""
    k, d, flux = 0.3, 1.44e-3, 1e4
    rows = []
    for level, n in enumerate((2, 4, 8)):
        geo = f"""SetFactory("OpenCASCADE");
Box(1) = {{0,0,0,0.01,0.01,{d}}};
Physical Volume(1) = {{1}};
Physical Surface(1) = {{5}};
Physical Surface(2) = {{6}};
Mesh.MeshSizeMax = {0.01 / n};
Mesh.MshFileVersion = 2.2;
"""
        sif = f"""Header
  Mesh DB "." "plate"
End
Simulation
  Simulation Type = Steady
  Steady State Max Iterations = 1
End
Body 1
  Equation = 1
  Material = 1
End
Material 1
  Heat Conductivity = {k}
  Density = 1
End
Equation 1
  Active Solvers(2) = 1 2
End
Solver 1
  Equation = Heat Equation
  Procedure = "HeatSolve" "HeatSolver"
  Variable = Temperature
  Linear System Solver = Direct
  Linear System Direct Method = Banded
End
Solver 2
  Exec Solver = After All
  Equation = Save
  Procedure = "SaveData" "SaveScalars"
  Filename = "out.dat"
  Variable 1 = Temperature
  Operator 1 = max
End
Boundary Condition 1
  Target Boundaries(1) = 1
  Temperature = 0
End
Boundary Condition 2
  Target Boundaries(1) = 2
  Heat Flux = {flux}
End
"""
        with tempfile.TemporaryDirectory() as folder:
            here = Path(folder)
            (here / "plate.geo").write_text(geo)
            (here / "case.sif").write_text(sif)
            for command in (
                ["gmsh", "-3", "plate.geo", "-o", "plate.msh"],
                ["ElmerGrid", "14", "2", "plate.msh", "-autoclean"],
                ["ElmerSolver", "case.sif"],
            ):
                run = subprocess.run(command, cwd=folder, capture_output=True, text=True)
                if run.returncode:
                    raise RuntimeError(f"{command}\n{run.stdout[-1500:]}{run.stderr[-500:]}")
            value = float((here / "out.dat").read_text().split()[0])
        rows.append({"mesh": level + 1, "value": value})
    return {"quantity": "plate temperature step, K", "expected": flux * d / k, "rows": rows}


SOLVERS = {
    "openems-line": openems_line,
    "openems-dipoles": openems_dipoles,
    "fasthenry": fasthenry,
    "fastercap": fastercap,
    "ngspice": ngspice,
    "elmer": elmer,
    "mom-dipoles": mom_dipoles,
    "mom-trace": mom_trace,
}


def judge(name, r, limits):
    """Pass when the finest mesh is right and refining it no longer moves the answer."""
    quality = limits["solver_quality"]
    last = r["rows"][-1]["value"]
    if r.get("db"):
        r["error"], r["allowed"], r["unit"] = (
            last - r["expected"],
            quality["known_answer_db"]["max"],
            "dB",
        )
        change = quality["mesh_change_s21_db"]["max"]
        moved = abs(last - r["rows"][-2]["value"]) if len(r["rows"]) > 1 else 0
    else:
        r["error"] = 100 * (last / r["expected"] - 1)
        r["allowed"], r["unit"] = quality["microstrip_impedance_error_pct"]["max"], "%"
        change = quality["mesh_change_pct"]["max"]
        moved = abs(100 * (last / r["rows"][-2]["value"] - 1))
    r["moved"], r["moved_allowed"] = moved, change
    r["ok"] = bool(abs(r["error"]) <= r["allowed"] and moved <= change)
    return {"solver": name, **r}


def main(names):
    limits = load("limits.yaml")
    folder = AUDIT / "results/solvers"
    folder.mkdir(parents=True, exist_ok=True)
    failed = False
    for name in names or SOLVERS:
        r = judge(name, SOLVERS[name](), limits) | {"method": method("solvers")}
        (folder / f"{name}.json").write_text(json.dumps(r, indent=1) + "\n")
        failed |= not r["ok"]
        values = ", ".join(f"{row['value']:.4g}" for row in r["rows"])
        print(
            f"{'ok  ' if r['ok'] else 'FAIL'} {name}: {r['quantity']} {values}, "
            f"expected {r['expected']:.4g}, error {r['error']:+.2f} {r['unit']}, "
            f"last mesh step {r['moved']:.2f}"
        )
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main(sys.argv[1:])
