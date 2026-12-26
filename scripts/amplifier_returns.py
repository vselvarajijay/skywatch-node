# /// script
# requires-python = ">=3.11"
# dependencies = ["shapely>=2.1,<3"]
# ///
"""Audit direct front copper from U4/U46 to GND vias above the first reference plane."""

import json
import math
from hashlib import sha256
from pathlib import Path

import shapely as sh
from parts import BOARD_NAME, HARDWARE_DIR

ROOT = Path("build/electronics")


def polygons(data):
    # KiCad stores holes as cuts from the outline.
    return sh.union_all([sh.Polygon(poly).buffer(0) for poly in data])


def protection(data):
    """Distance along each actual signal route to the projected ESD pad center."""
    pads = {
        key: (net, sh.Point(pos), polygons(poly))
        for key, net, pos, poly in data["pads"]
        if key in {"J2.1", "J3.1", "J4.1", "D4.1", "D21.1", "D22.1"}
    }
    panels = []
    for port, diode in (("J2", "D4"), ("J3", "D21"), ("J4", "D22")):
        net, launch, _ = pads[port + ".1"]
        signal, center, land = pads[diode + ".1"]
        tracks = [
            (sh.LineString([start, end]), width)
            for n, start, end, width in data["tracks"]
            if n == net
        ]
        path = sh.line_merge(sh.MultiLineString([line for line, _ in tracks]))
        if net != signal or path.geom_type != "LineString" or path.distance(launch) > 1e-5:
            raise ValueError(f"Review the current launch geometry at {port}")
        overlap = sh.union_all([line.buffer(w / 2) for line, w in tracks]).intersection(land)
        if not overlap.area:
            raise ValueError(f"{diode} has no top trace contact")
        along = abs(path.project(launch) - path.project(center))
        print(
            f"{port} to {diode} along {along:.3f} mm, offset {path.distance(center):.3f} mm,"
            f" signal pad overlap {overlap.area / land.area:.1%}"
        )
        panels.append(evaluate(data, diode, diode=True))
    return panels


def evaluate(data, ref, *, diode=False):
    pins = {
        key.split(".")[1]: (net, pos, polygons(poly))
        for key, net, pos, poly in data["pads"]
        if key.startswith(ref + ".")
    }
    expected = {"1", "2"} if diode else {"1", "2", "3", "4"}
    returns = ["2"] if diode else ["2", "4"]
    if set(pins) != expected or any(pins[i][0] != "GND" for i in returns):
        raise ValueError(f"Unexpected pinout at {ref}")
    x, y = [sum(p[1][i] for p in pins.values()) / len(pins) for i in (0, 1)]
    view = sh.box(x - 3, y - 3, x + 3, y + 3)
    top = polygons(data["planes"]["F.Cu"]).intersection(view)
    inner = polygons(data["planes"]["In1.Cu"]).intersection(view)
    ground, signals = [top], []
    for _, net, pos, poly in data["pads"]:
        if math.dist(pos, (x, y)) <= 10:
            (ground if net == "GND" else signals).append(polygons(poly))
    for net, start, end, width in data["tracks"]:
        (ground if net == "GND" else signals).append(sh.LineString([start, end]).buffer(width / 2))
    nearby = []
    for net, pos, diameter, drill in data["vias"]:
        center = sh.Point(pos)
        if center.distance(view) > diameter / 2:
            continue
        land = center.buffer(diameter / 2)
        (ground if net == "GND" else signals).append(land)
        nearby.append((net, pos, land, center.buffer(drill / 2)))
    holes = sh.union_all([v[3] for v in nearby])
    front = sh.union_all(ground).intersection(view).difference(holes)
    signal = sh.union_all(signals).intersection(view).difference(holes)
    segments = []
    for pin in returns:
        _, pos, pad = pins[pin]
        matches = []
        for net, other, land, hole in nearby:
            if net != "GND" or math.dist(pos, other) > 1.5:
                continue
            route = sh.LineString([pos, other])
            # Copper up to the target drill. Do not let any other hole cut the strip.
            strip = route.buffer(0.075).difference(hole.buffer(1e-6))
            if front.covers(strip) and inner.intersection(land.difference(hole)).area > 0:
                matches.append((route.length, other, pad.distance(land)))
                segments.append(route)
        coverage = inner.intersection(pad).area / pad.area
        print(f"{ref}.{pin} {pos} In1 fill under land {coverage:.1%}, {len(matches)} direct")
        for length, via, gap in sorted(matches):
            print(f"  {via} center {length:.3f} mm, edge gap {gap:.3f} mm")
    return (x, y), pins, front, signal, holes.intersection(view), segments


def draw(panels, *, diodes=False):
    width = 1710 if diodes else 1160
    title = "Antenna protection and ground returns" if diodes else "Amplifier ground returns"
    labels = (
        ("D4  ·  J2 airband", "D21  ·  J3 aircraft", "D22  ·  J4 Remote ID")
        if diodes
        else ("U4  ·  Airband", "U46  ·  Aircraft")
    )

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="748" '
        f'viewBox="0 0 {width} 748" font-family="Helvetica,Arial,sans-serif">',
        f"<title>{title}</title>",
        f'<rect width="{width}" height="748" fill="#f3f7f9"/>',
    ]

    def text(x, y, content, size=18, color="#133347", anchor="start"):
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="bold" '
            f'fill="{color}" text-anchor="{anchor}">{content}</text>'
        )

    text(40, 39, "SKYWATCH   /   EXISTING FOUR-LAYER BOARD", 17, "#006d62")
    text(40, 82, title, 36)
    for i, ((x, y), pins, ground, signal, holes, routes) in enumerate(panels):
        cx, cy = 305 + i * 550, 399
        text(cx - 258, 119, labels[i], 21)

        def screen(coord, cx=cx, cy=cy, x=x, y=y):
            return (cx + (coord[0] - x) * 86, cy + (coord[1] - y) * 86)

        svg.append(f'<rect x="{cx - 258}" y="{cy - 258}" width="516" height="516" fill="white"/>')
        for shape, color in ((ground, "#9bd6cc"), (signal, "#f5c785"), (holes, "#183748")):
            for piece in sh.get_parts(shape):
                if piece.geom_type != "Polygon" or piece.is_empty:
                    continue
                path = ""
                for ring in (piece.exterior, *piece.interiors):
                    path += (
                        "M"
                        + " ".join("{:.2f},{:.2f}".format(*screen(pt)) for pt in ring.coords)
                        + "Z"
                    )
                svg.append(f'<path d="{path}" fill="{color}" fill-rule="evenodd"/>')
        for route in routes:
            xa, ya = screen(route.coords[0])
            xb, yb = screen(route.coords[1])
            svg.append(
                f'<line x1="{xa}" y1="{ya}" x2="{xb}" y2="{yb}" stroke="#006458" stroke-width="5"/>'
            )
        for number, (net, pos, pad) in pins.items():
            path = (
                "M"
                + " ".join("{:.2f},{:.2f}".format(*screen(pt)) for pt in pad.exterior.coords)
                + "Z"
            )
            color = "#006458" if net == "GND" else "#98410e"
            svg.append(f'<path d="{path}" fill="{color}"/>')
            px, py = screen(pos)
            text(px, py + 7, number, 20, "white", "middle")
    text(48, 697, "GND copper", 18, "#006458")
    text(237, 697, "Other copper", 18, "#98410e")
    text(432, 697, "Dark circles show drills. Green lines mark direct returns within 1.5 mm.", 17)
    text(
        48,
        728,
        "6 × 6 mm views. Pin 1 connects to the antenna feed. Pin 2 connects to ground."
        if diodes
        else "6 × 6 mm views. Ground on 2 and 4, RF input on 3, output and bias on 1.",
        17,
    )
    return "\n".join([*svg, "</svg>", ""])


if __name__ == "__main__":
    data = json.loads((ROOT / "amplifiers.json").read_text())
    if (
        data["board_sha256"]
        != sha256((HARDWARE_DIR / f"{BOARD_NAME}.kicad_pcb").read_bytes()).hexdigest()
    ):
        raise ValueError("Stale board data. Run scripts/amplifier_geometry.py in KiCad.")
    (ROOT / "antenna-protection.svg").write_text(draw(protection(data), diodes=True))
    result = [evaluate(data, ref) for ref in ("U4", "U46")]
    (ROOT / "amplifier-returns.svg").write_text(draw(result))
