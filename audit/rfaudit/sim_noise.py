"""Noise from board traces into each antenna.

    python3 -m rfaudit.sim_noise

Worked out backwards, which gives the same answer: drive each antenna, find the field on the
ground sheet with the method of moments, and add up what the trace picks up from it with the
equations for a line in an outside field (Taylor's). The field is smooth across the board, so
the 0.19 mm under the trace needs no mesh.

The trace is the longest straight F.Cu part of the net, on the board's own prepreg, with a 50 ohm
generator at one end and nothing at the other. antenna_model.py describes the assumed antennas.
"""

import json

import numpy as np

from .antenna_model import WHIPS, metal, shapes
from .common import ROOT, Result, judge, load, save
from .layout_rules import Copper, structure_hash
from .mom import C0, EPS0, MU0
from .solvers import db20, hammerstad

GHZ = (0.118, 0.1275, 0.137, 0.977, 0.979, 1.089, 1.091, 2.4, 2.44, 2.48)
SHOWN = (0.1275, 0.979, 1.089, 2.44)
TRACES = {"lo": "CLK_LO", "i2s_bit_clock": "I2S_BCLK", "usb": "USB_DP_C", "buck": "BUCK_SW"}


def trace_box(copper, net):
    """The net's longest straight F.Cu part, snapped to the axis it mostly follows."""
    tracks = [t for t in copper.tracks(net) if t[0] == "F.Cu"]
    _, line, width = max(tracks, key=lambda t: t[1].length)
    (ax, ay), (bx, by) = line.coords
    if abs(ax - bx) >= abs(ay - by):
        y = (ay + by) / 2
        return min(ax, bx), y - width / 2, max(ax, bx), y + width / 2
    x = (ax + bx) / 2
    return x - width / 2, min(ay, by), x + width / 2, max(ay, by)


def pickup(board, solution, ghz, box, height, dk, ohms=50, points=200):
    """S from each port of the board to the near end of the trace over `box`."""
    y, current = solution
    x0, y0, x1, y1 = box
    axis = 0 if x1 - x0 > y1 - y0 else 1
    length, width = (x1 - x0, y1 - y0) if axis == 0 else (y1 - y0, x1 - x0)
    z0, dk_line = hammerstad(width, height, dk)
    # The field spreads past both ends, as if the trace were longer. Hammerstad, 1975
    u = width / height
    longer = 0.412 * height * (dk_line + 0.3) / (dk_line - 0.258) * (u + 0.264) / (u + 0.8)
    box = [
        v + longer * sign * (k % 2 == axis) for k, (v, sign) in enumerate(zip(box, (-1, -1, 1, 1)))
    ]
    length += 2 * longer
    at = (np.arange(points) + 0.5) / points * length
    middle = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
    where = np.tile(middle, (points, 1))
    where[:, axis] = box[axis] + at
    along, charge = board.surface(where, axis, current, ghz)
    w, h = 2e9 * np.pi * ghz, height * 1e-3
    beta, farads = w * np.sqrt(dk_line) / C0, np.sqrt(dk_line) / C0 / z0
    # What the outside field puts into each metre: volts along the line, amps into it
    volts = 1j * w * MU0 * h * along / 2
    amps = -1j * w * farads * h * charge / 2 / EPS0 / dk
    # By reciprocity, how each reaches the near end: the line driven with 1 A there
    angle, rest = beta * length * 1e-3, beta * (length - at) * 1e-3
    into = 1 / (1 / ohms + 1j * np.tan(angle) / z0)
    v, i = into * np.cos(rest) / np.cos(angle), 1j * into * np.sin(rest) / np.cos(angle) / z0
    step = length * 1e-3 / points
    end = (v[:, None] * amps - i[:, None] * volts).sum(axis=0) * step
    # Each port in turn has 2 V behind 50 ohm, which is a wave of 1 V. The others have 50 ohm
    return end @ (2 * np.linalg.inv(np.eye(len(y)) + ohms * y))


def main():
    geometry = json.loads((ROOT / "build/audit/geometry.json").read_text())
    copper, found = Copper(geometry), {}
    height, dk, *_ = copper.dielectric()
    boxes = {source: trace_box(copper, net) for source, net in TRACES.items()}
    ground, wires, gaps = shapes(geometry)
    for mesh in ("rough", "fine"):
        board = metal(ground, wires, gaps, mesh)
        for ghz in GHZ:
            solution = board.solve(ghz)
            for source, box in boxes.items():
                s = db20(pickup(board, solution, ghz, box, height, dk))
                for whip in WHIPS:
                    value = float(s[list(gaps).index(whip)])
                    found.setdefault((f"{source}>{whip}", mesh), []).append((ghz, value))
        del board  # gigabytes, and the next mesh needs the room
    limit = load("limits.yaml")["solver_quality"]["mesh_change_s21_db"]["max"]
    results, paths = [], {}
    for name in (f"{source}>{whip}" for source in TRACES for whip in WHIPS):
        values = found[name, "fine"]
        moved, worst = max((abs(a - b), f) for (f, a), (_, b) in zip(values, found[name, "rough"]))
        shown = ", ".join(f"{v:.1f} dB at {1000 * f:.0f}" for f, v in values if f in SHOWN)
        text = (
            f"{name}: {shown} MHz. Moves up to {moved:.2f} dB between meshes, "
            f"at {1000 * worst:.0f} MHz"
        )
        margin = limit - moved
        results.append(
            Result(f"noise/{name}", "coupling", judge(margin), "SIMULATED", text, margin)
        )
        paths[name] = [[1000 * f, round(v, 2)] for f, v in values]
    save("noise", structure_hash(geometry, "all_copper"), results, paths=paths)


if __name__ == "__main__":
    main()
