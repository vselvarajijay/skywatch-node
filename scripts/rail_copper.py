# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2.0,<3", "scipy>=1.14,<2", "shapely>=2.1,<3"]
# ///
"""Compare the positive supply path on refilled KiCad boards. Run with make rail-study."""

import json
from collections import defaultdict
from hashlib import sha256
from math import pi
from pathlib import Path

import numpy as np
import shapely as sh
from parts import BOARD_NAME, HARDWARE_DIR
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve

ROOT = Path("build/rails")
RHO = 0.017241  # mΩ·mm, reference annealed copper at 20 °C
TERMINALS = ("L33.2", "R115.1", "U40.2", "U41.2", "FB5.1")
LOADS = np.array([0.5, 0.6, 0.019])  # A, supply sizing scenario, not a measured peak


def shape(outlines):
    # KiCad fractures its filled polygons along zero-width cuts leading to voids.
    return sh.union_all([sh.Polygon(p).buffer(0) for p in outlines])


def read_board(name):
    return read_extract(ROOT / f"{name}.json", HARDWARE_DIR / f"{BOARD_NAME}.kicad_pcb")


def read_extract(extraction, board):
    data = json.loads(extraction.read_text())
    if sha256(board.read_bytes()).hexdigest() != data["board_sha256"]:
        raise ValueError("Stale copper extraction. Run make rail-study.")
    copper, heights, depth = {}, {}, 0.0
    for layer, material, thickness, _ in data["stack"]:
        if material == "copper":
            copper[layer], heights[layer] = thickness, depth + thickness / 2
        depth += thickness
    return data, copper, heights


def artwork(data):
    sheets, inner = defaultdict(list), defaultdict(list)
    pads = {name: shape(rows) for name, rows in data["pads"].items()}
    sheets["F.Cu"].extend(pads.values())
    for net, layer, rows in data["zones"]:
        if net == "+3V3":
            sheets[layer].append(shape(rows))
        if layer == "In2.Cu":
            inner[net].append(shape(rows))
    for net, layer, a, b, width in data["tracks"]:
        if net == "+3V3":
            sheets[layer].append(sh.LineString([a, b]).buffer(width / 2))
    # Through barrels on the six-layer trial have no back rail to feed.
    layers = [name for name, kind, *_ in data["stack"] if kind == "copper"]
    wanted = {
        ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"): {"F.Cu", "In2.Cu", "B.Cu"},
        ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"): {"F.Cu", "In2.Cu"},
    }
    if set(sheets) != wanted.get(tuple(layers)):
        raise ValueError("Review +3V3 layers and barrel paths")
    for center, diameter, _ in data["vias"]:
        for shapes in sheets.values():
            shapes.append(sh.Point(center).buffer(diameter / 2))
    return (
        {layer: sh.union_all(parts) for layer, parts in sheets.items()},
        {net: sh.union_all(parts) for net, parts in inner.items()},
        pads,
    )


def raster(geometry, pitch):
    xmin, ymin, xmax, ymax = geometry.bounds
    x = (np.arange(np.floor(xmin / pitch), np.ceil(xmax / pitch)) + 0.5) * pitch
    y = (np.arange(np.floor(ymin / pitch), np.ceil(ymax / pitch)) + 0.5) * pitch
    mask = sh.intersects_xy(geometry, x[None, :], y[:, None])
    iy, ix = np.nonzero(mask)
    return x[ix], y[iy], mask


def grid_edges(nodes):
    for a, b in ((nodes[:, :-1], nodes[:, 1:]), (nodes[:-1], nodes[1:])):
        keep = (a >= 0) & (b >= 0) & (a != b)
        yield a[keep], b[keep]


def solve(edges, rhs, anchor):
    """Solve a resistive network in mΩ, A and mV. Reject detached terminals."""
    i, j, g = (np.concatenate(v) for v in zip(*edges))
    size = len(rhs)
    off = coo_matrix((-g, (i, j)), shape=(size, size)).tocsr()
    matrix = off + off.T
    matrix.setdiag(-np.asarray(matrix.sum(axis=1)).ravel())
    _, groups = connected_components(matrix, directed=False)
    active = groups == groups[anchor]
    if np.any(rhs[~active]) or not np.allclose(rhs.sum(axis=0), 0, atol=1e-10):
        raise ValueError("Disconnected load or nonconserving source")
    active[anchor] = False
    solution = np.zeros_like(rhs)
    m = matrix[active, :][:, active].tocsc()
    solution[active] = spsolve(m, rhs[active], permc_spec="MMD_AT_PLUS_A").reshape(-1, rhs.shape[1])
    if not np.allclose(matrix @ solution, rhs, rtol=1e-6, atol=1e-8):
        raise ValueError("Failed node current balance")
    return solution, groups


def drops(board, pitch, wall=0.020):
    """Finite-volume sheet cells joined by via barrel segments. Positive means below sense."""
    data, copper, heights = board
    sheets, _, pads = artwork(data)
    contacts, edges, size = {}, [], 0
    previous = None
    prev_ids = None
    for layer in sorted(sheets, key=heights.get):
        x, y, mask = raster(sheets[layer], pitch)
        ids = np.arange(len(x))
        barrels = []
        for (cx, cy), diameter, drill in data["vias"]:
            if drill / 2 + pitch / 2 >= diameter / 2:
                raise ValueError("Grid too coarse for annulus")
            # All cells touching the bore share a potential. No in-plane shunt across its hole.
            hit = (x - cx) ** 2 + (y - cy) ** 2 <= (drill / 2 + pitch / 2) ** 2
            if not hit.any():
                raise ValueError("Missing via")
            ids[hit] = ids[hit][0]
            barrels.append(ids[hit][0])
        _, ids = np.unique(ids, return_inverse=True)
        ids += size
        size = int(ids.max()) + 1
        cells = np.full(mask.shape, -1, dtype=np.int32)
        cells[mask] = ids
        for a, b in grid_edges(cells):
            edges.append((a, b, np.full(len(a), copper[layer] / RHO)))
        if layer == "F.Cu":
            for name in TERMINALS:
                contacts[name] = ids[sh.intersects_xy(pads[name], x, y)]
        if previous is not None:
            length = heights[layer] - heights[previous]
            area = np.array([pi * drill * wall for _, _, drill in data["vias"]])
            edges.append((prev_ids, ids[barrels], area / (RHO * length)))
        previous, prev_ids = layer, ids[barrels]

    source, sense, *loads = [contacts[ref] for ref in TERMINALS]
    if any(len(contact) == 0 for contact in contacts.values()):
        raise ValueError("Missing contact")
    rhs = np.zeros((size, len(loads)))
    for col, load in enumerate(loads):
        np.add.at(rhs[:, col], load, 1 / len(load))
        np.add.at(rhs[:, col], source, -1 / len(source))
    v, groups = solve(edges, rhs, source[0])
    if any(np.any(groups[a] != groups[source[0]]) for a in contacts.values()):
        raise ValueError("Open terminal")
    return np.array([v[a].mean(axis=0) for a in loads]) - v[sense].mean(axis=0)


def references(data, before, after):
    """Back signal centerlines losing any adjacent In2 fill or changing net."""
    changes = defaultdict(lambda: [0.0, 0.0])
    filled = sh.union_all(list(after.values()))
    for ref, polygons in before.items():
        lost = polygons.difference(filled)
        swapped = polygons.intersection(filled).difference(after[ref])
        for net, layer, a, b, _ in data["tracks"]:
            if layer != "B.Cu" or net in ("GND", "+3V3", "+5V"):
                continue
            line = sh.LineString([a, b])
            changes[net][0] += line.intersection(lost).length
            changes[net][1] += line.intersection(swapped).length
    return {n: tuple(round(x, 4) for x in d) for n, d in changes.items() if max(d) > 1e-4}


def verify_solver():
    # 10 equal series steps in each of 5 parallel rows. One ampere end to end.
    ids = np.arange(55).reshape(5, 11)
    edges = [(a, b, np.full(len(a), 0.035 / RHO)) for a, b in grid_edges(ids)]
    rhs = np.zeros((55, 1))
    rhs[ids[:, 0]] = -0.2
    rhs[ids[:, -1]] = 0.2
    v, _ = solve(edges, rhs, 0)
    np.testing.assert_allclose(v[ids[:, -1]], 2 * RHO / 0.035)
    # Deliberately disconnect the sinks.
    try:
        solve(edges[1:], rhs, 0)
    except ValueError:
        return
    raise ValueError("Solver accepted an open feed")


def main():
    verify_solver()
    control = read_board("control")
    before = artwork(control[0])[1]
    for name in ("control", "wide", "edge"):
        board = read_board(name)
        data = board[0]
        area = artwork(data)[1]
        south = area["+3V3"].intersection(sh.box(100, 150, 164, 181))
        print(
            name,
            "south In2 mm²",
            round(south.area, 2),
            "U40 overlap",
            round(south.intersection(sh.box(101, 161.5, 119, 181)).area, 2),
        )
        print(
            "GND under U40 mm²",
            round(area["GND"].intersection(sh.box(101, 161.5, 119, 181)).area, 2),
        )
        changes = references(data, before, area)
        print("In2 lost / swapped mm", changes, flush=True)
        if name == "edge":
            cleared = before["+3V3"].difference(area["+3V3"])
            nearest = min(
                sh.LineString([a, b]).distance(cleared) - width / 2
                for net, layer, a, b, width in data["tracks"]
                if layer == "B.Cu" and net not in {"GND", "+3V3", "+5V"}
            )
            print("Minimum clearance from changed area to back signals mm", round(nearest, 3))
            if changes or nearest <= 0:
                raise ValueError("A back track lost or changed its reference")
        coarse = None
        for pitch in (0.1, 0.05):
            r = drops(board, pitch)
            print(
                f"{pitch} mm: U40, U41, FB5 drop (mV) relative to R115:",
                (r @ LOADS).round(4),
                flush=True,
            )
            if coarse is None:
                coarse = r
            elif np.max(np.abs((r - coarse) @ LOADS)) > 0.05:
                raise ValueError("Refine the grid before comparing millivolt drops")
        print("Transfer mΩ, load columns in the same order", r.round(4), sep="\n")


if __name__ == "__main__":
    main()
