"""Full-board antenna coupling with the method of moments.

    python3 -m rfaudit.sim_antennas

Coupling is what two matched antennas would pass, so mismatch gets no credit. antenna_model.py
describes the board and the assumed antennas. The board's FR4 is left out. Palace solves the same
metal with and without it, and the difference is reported. Runs in the skywatch-audit-palace image.
"""

import json

import numpy as np

from .antenna_model import ANTENNAS, metal, shapes
from .common import ROOT, Result, judge, load, save
from .fem import bounds, rectangle, solve
from .layout_rules import structure_hash
from .mom import C0, s_matrix
from .solvers import coupling_db

GHZ = (0.978, 1.09, 2.402, 2.44, 2.48)
PAIRS = ("U40-antenna>J4", "U40-antenna>J3", "U40-antenna>J2", "J4>J3", "J3>J2", "J4>J2")
FR4 = 1.4, 4.6  # thickness in mm, permittivity


def matched(s, names=ANTENNAS):
    """{pair: coupling in dB once both antennas are matched}"""
    found = {}
    for pair in PAIRS:
        i = [names.index(n) for n in pair.split(">")]
        found[pair] = coupling_db(s[np.ix_(i, i)])
    return found


def with_and_without_fr4(geometry, ghz):
    """Palace, twice on one mesh. Its walls are not perfect, but they cancel in the difference."""
    ground, wires, gaps = shapes(geometry)
    thick, dk = FR4
    ports = {n: (rectangle(*box, thick), "+Y") for n, box in gaps.items()}
    sheets = [rectangle(*box, thick) for box in (ground, *wires)]
    x0, y0, x1, y1 = ground
    sizes = [(bounds(ring), 1.5) for ring in [*sheets[1:], *(r for r, _ in ports.values())]]
    sizes.append(((x0, y0, 0, x1, y1, thick), 4))
    for a, b, c, d in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
        sizes.append(((a, b, 0, c, d, thick), 1.5))
    wave = C0 / ghz / 1e6
    answers = []
    for value in (dk, 1.0):
        block = [((x0, y0, 0, x1, y1, thick), value)]
        s, _ = solve([ghz], block, sheets, ports, ANTENNAS, sizes, wave / 6, wave, order=2)
        grid = np.array([[s[a, d][0] for d in ANTENNAS] for a in ANTENNAS])
        answers.append(matched(grid))
    return {pair: answers[0][pair] - answers[1][pair] for pair in PAIRS}


def main():
    geometry = json.loads((ROOT / "build/audit/geometry.json").read_text())
    quality, results = load("limits.yaml")["solver_quality"], []
    limit, paths, runs, power = quality["mesh_change_s21_db"]["max"], {}, {}, 0
    for mesh in ("rough", "fine"):
        board = metal(*shapes(geometry), mesh)
        for ghz in GHZ:
            s = s_matrix(board.solve(ghz)[0])
            power = max(power, (abs(s) ** 2).sum(axis=0).max())
            runs[mesh, ghz] = matched(s)
        del board  # gigabytes, and the next mesh needs the room
    for pair in PAIRS:
        for ghz in GHZ:
            value = runs["fine", ghz][pair]
            moved = abs(value - runs["rough", ghz][pair])
            text = (
                f"{pair} at {1000 * ghz:.0f} MHz: {value:.1f} dB. "
                f"Moves {moved:.2f} dB between meshes"
            )
            margin, name = limit - moved, f"coupling/{pair}/{1000 * ghz:.0f}"
            results.append(Result(name, "coupling", judge(margin), "SIMULATED", text, margin))
            paths.setdefault(pair, []).append([1000 * ghz, round(value, 2)])
    margin = quality["passive_power_sum"]["max"] - power
    text = f"At most {power:.4f} of the power put in comes out of the four antennas"
    results.append(
        Result("coupling/passive", "coupling", judge(margin), "SIMULATED", text, margin, "")
    )
    for ghz in (1.09, 2.44):
        effect = with_and_without_fr4(geometry, ghz)
        for pair, change in effect.items():
            text = (
                f"{pair} at {1000 * ghz:.0f} MHz: the board's FR4, left out here, "
                f"changes it by {change:+.2f} dB"
            )
            name, data = f"coupling/fr4/{pair}/{1000 * ghz:.0f}", {"change_db": round(change, 3)}
            results.append(Result(name, "coupling", "INFO", "SIMULATED", text, data=data))
    save("coupling", structure_hash(geometry, "antennas"), results, paths=paths)


if __name__ == "__main__":
    main()
