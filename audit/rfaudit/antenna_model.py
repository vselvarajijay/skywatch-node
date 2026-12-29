"""The board and its antennas as flat metal, for antenna and noise coupling.

The board is a solid ground sheet that ends where In1 does. No antenna is specified, so each is
ASSUMED: straight quarter-wave wires at J2, J3 and J4, in the plane of the board, and an
inverted F in U40's antenna area tuned near 2.44 GHz. They are 1 mm wide strips with a 1 mm gap.
"""

import numpy as np

from .mom import C0, Metal, spread

WHIPS = {"J4": 2.44, "J3": 1.03, "J2": 0.1275}  # GHz
ANTENNAS = ("U40-antenna", *WHIPS)
WIRE, GAP = 1.0, 1.0
# mm: largest cell on the board, along the wires, and beside an edge
MESHES = {"rough": (4.5, 2.4, 0.4), "fine": (3.0, 1.6, 0.25)}


def shapes(geometry):
    """(ground, wires, gaps), each piece as (x0, y0, x1, y1). `gaps` holds the ports by name."""
    parts, ((x0, y0), (x1, y1)) = geometry["parts"], geometry["bounds"]
    u40 = parts["U40"][0]
    feed, short, right, arm = u40 - 4, u40 - 8, u40 + 9, y1 + 5
    wires = [
        (short, y1, short + WIRE, arm + WIRE),
        (feed, y1 + GAP, feed + WIRE, arm + WIRE),
        (short, arm, right, arm + WIRE),
    ]
    gaps = {"U40-antenna": (feed, y1, feed + WIRE, y1 + GAP)}
    for name, ghz in WHIPS.items():
        a, b, length = parts[name][0] - WIRE / 2, y0 - GAP, C0 / ghz / 1e6 / 4 * 0.96
        wires.append((a, b - length, a + WIRE, b))
        gaps[name] = a, b, a + WIRE, y0
    return (x0, y0, x1, y1), wires, gaps


def metal(ground, wires, gaps, mesh):
    """The metal cut into cells, small near edges."""
    pieces = [ground, *wires, *gaps.values()]
    ports = {n: (a, c, (b + d) / 2) for n, (a, b, c, d) in gaps.items()}
    x = [v for a, _, c, _ in pieces for v in (a, c)]
    y = [v for _, b, _, d in pieces for v in (b, d)] + [at for *_, at in ports.values()]
    board, wire, edge = MESHES[mesh]
    below = [v for v in y if v <= ground[1]]
    y = np.union1d(spread(below, wire, edge), spread([v for v in y if v >= ground[1]], board, edge))
    return Metal(pieces, ports, spread(x, board, edge), y)
