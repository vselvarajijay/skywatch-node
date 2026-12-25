"""The case for the single-unit receiver: Jetson carrier on top, radio deck below.

    python3 scripts/carrier_case.py write    write hardware/carrier/ and the pieces for the pictures
    python3 scripts/carrier_case.py check    check the fit, and that hardware/carrier/ is up to date

Use `make case` and `make check-case`, which install the CAD library.

The carrier board does not exist yet. Its size and connector positions in carrier_parts.py are a
proposal, and this case shows whether everything fits. The radio deck's holes and connectors come
from scripts/layout_radio.py.

Axes: x to the right, y to the back, z up, in mm. Antennas are at the front, ports at the back.
"""

import argparse
import math
import sys
from pathlib import Path

import carrier_parts as parts
from build123d import (
    Circle,
    Compound,
    Cylinder,
    Pos,
    Rectangle,
    RectangleRounded,
    RegularPolygon,
    Rot,
    export_step,
    export_stl,
    extrude,
    import_step,
    import_svg,
    scale,
)
from carrier_parts import BACK, BOTTOM_FACE, DECK_FACE, FLOOR, LOW, PORTS, TOP_FACE, block, tube

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "hardware/carrier"
PICTURE_PARTS = ROOT / "build/case/parts"
LOGO = ROOT / "hardware/radio-board/skywatch-logo.svg"

WALL = 2.5
GAP = 0.75
LEFT, RIGHT = -GAP - WALL, parts.WIDTH + GAP + WALL
FRONT = -0.6 - WALL
REAR = BACK  # connector faces are flush with the back
LID_BOTTOM = math.ceil(parts.HEATSINK_TOP) + 4
LID_TOP = LID_BOTTOM + WALL

ANTENNA_Z = DECK_FACE - 0.5
SPLIT = ANTENNA_Z  # the tray and the cover meet at the middle of the antenna connectors
TAB_YS = (30.0, 56.0)
TAB_TOP = BOTTOM_FACE - 0.6
TAB_SCREW_Z = 17.5
INSERT_HOLE = 2.0  # radius, for M3 heat-set inserts. Follow the insert's own datasheet.
SCREW_HOLE = 1.7
SLOT = 3.0


def shell(z0, z1, inset=0.0, radius=3.0):
    width, depth = RIGHT - LEFT - 2 * inset, REAR - FRONT - 2 * inset
    outline = RectangleRounded(width, depth, max(radius - inset, 0.5))
    return Pos((LEFT + RIGHT) / 2, (FRONT + REAR) / 2, z0) * extrude(outline, z1 - z0)


def grille(center, half_width, half_depth, z0, z1, keep=lambda x, y: True):
    """Hexagonal holes that fill a rectangle, with one hole at its center."""
    size, web = 6.4, 1.8
    pitch = size + web
    row_pitch = pitch * math.sqrt(3) / 2
    rows = int((half_depth - size / 2) / row_pitch)
    columns = int(half_width / pitch) + 1
    hexagon = RegularPolygon(size / 2, 6, major_radius=False, rotation=30)
    holes = []
    for row in range(-rows, rows + 1):
        for column in range(-columns, columns + 1):
            x = column * pitch + (pitch / 2 if row % 2 else 0)
            y = row * row_pitch
            if abs(x) + size / 2 <= half_width and keep(x, y):
                holes.append(Pos(center[0] + x, center[1] + y, z0) * extrude(hexagon, z1 - z0))
    return holes


def antenna_openings():
    """Square holes for the connector bodies, and a recess so that a plug can screw on fully."""
    cuts = []
    for ref in ("J2", "J3"):
        x, _ = parts.deck_part(ref)
        cuts.append(block(x - 3.8, FRONT - 1, x + 3.8, 0, ANTENNA_Z - 3.8, ANTENNA_Z + 3.8))
        cuts.append(Pos(x, FRONT, ANTENNA_Z) * Rot(90) * Cylinder(7, 2))
    return cuts


def port_window():
    """One stepped opening over the ports, open at the bottom so that the cover lowers over them."""
    ports = list(PORTS.values())
    edges = [ports[0][0] - 0.6]
    edges += [(a[1] + b[0]) / 2 for a, b in zip(ports, ports[1:])]
    edges.append(ports[-1][1] + 0.6)
    return [
        block(
            x0, REAR - 6, x1, REAR + 1, 0, TOP_FACE + height + 1.7
        )  # the Ethernet jack has springs on top
        for x0, x1, (_, _, height) in zip(edges, edges[1:], ports)
    ]


def tray():
    body = shell(0, SPLIT) - shell(FLOOR, 100, WALL)
    # The back rises to the carrier, under the ports.
    x0, x1 = PORTS["power-jack"][0] - 0.2, PORTS["usb-c"][1] + 0.2
    body += block(x0, REAR - 1.7, x1, REAR, 0, BOTTOM_FACE - 0.3)

    for x, y in parts.deck_holes():
        body += tube(x, y, FLOOR, DECK_FACE, 3.6)
        body -= tube(x, y, -1, 100, SCREW_HOLE)
        body -= tube(x, y, -1, 2, 3.1)  # screw head
    for x, y in parts.SUPPORTS:
        body += tube(x, y, FLOOR, BOTTOM_FACE, 3.6)
        body -= tube(x, y, BOTTOM_FACE - 8, 100, INSERT_HOLE)

    # Tabs inside the cover's walls take its four side screws.
    for y in TAB_YS:
        for x0, x1 in ((LEFT + WALL - 0.5, 4.4), (parts.WIDTH - 4.4, RIGHT - WALL + 0.5)):
            body += block(x0, y - 6, x1, y + 6, FLOOR, SPLIT)
            inner = (max(x0, LEFT + WALL + 0.2), min(x1, RIGHT - WALL - 0.2))
            body += block(inner[0], y - 6, inner[1], y + 6, SPLIT, TAB_TOP)
            hole = Rot(0, 90) * Cylinder(INSERT_HOLE, 12)
            body -= Pos(inner[0] if x0 < 0 else inner[1], y, TAB_SCREW_Z) * hole

    for cut in antenna_openings():
        body -= cut
    for hole in grille((55, 40), 40, 30, -1, FLOOR + 1, clear_of_posts):
        body -= hole
    return body


def clear_of_posts(x, y):
    return all(math.hypot(55 + x - px, 40 + y - py) > 8 for px, py in parts.deck_holes())


def cover():
    body = shell(SPLIT, LID_TOP) - shell(0, LID_BOTTOM, WALL)
    # Thinner at the back, so that plugs reach the connectors.
    body -= block(LEFT + WALL, REAR - WALL - 1, RIGHT - WALL, REAR - 1.7, 0, LID_BOTTOM)
    for cut in port_window() + antenna_openings():
        body -= cut
    for y in TAB_YS:
        body -= Pos(parts.WIDTH / 2, y, TAB_SCREW_Z) * Rot(0, 90) * Cylinder(SCREW_HOLE, 200)
    x, z = parts.JACK
    body -= Pos(x, FRONT, z) * Rot(90) * Cylinder(5.7, 20)

    # Air: in above the fan, out through the front, sides and back.
    reach = parts.FAN_DIAMETER / 2 + 4
    for hole in grille(
        parts.fan_position(),
        30,
        22,
        LID_BOTTOM - 1,
        LID_TOP + 1,
        lambda x, y: math.hypot(x, y) < reach,
    ):
        body -= hole
    low, high = TOP_FACE + 5, LID_BOTTOM - 5
    for x in range(46, 98, 7):
        body -= block(x, FRONT - 1, x + SLOT, 0, low, high)
    for y in range(8, 80, 7):
        body -= block(LEFT - 1, y, RIGHT + 1, y + SLOT, low, high)
    for x in range(62, 100, 7):
        body -= block(x, REAR - 6, x + SLOT, REAR + 1, TOP_FACE + 12, high)

    return body - markings()


# Letters as strokes on a grid 2 wide and 4 high, so that no font has to be installed.
LETTERS = {
    "0": ["0,0 2,0 2,4 0,4 0,0"],
    "1": ["0.4,3.2 1.2,4 1.2,0"],
    "3": ["0,4 2,4 2,0 0,0", "0.5,2 2,2"],
    "7": ["0,4 2,4 0.8,0"],
    "8": ["0,0 2,0 2,4 0,4 0,0", "0,2 2,2"],
    "9": ["0,0 2,0 2,4 0,4 0,2 2,2"],
    "-": ["0.2,2 1.8,2"],
    "A": ["0,0 1,4 2,0", "0.4,1.4 1.6,1.4"],
    "D": ["0,0 0,4 1.2,4 2,3.2 2,0.8 1.2,0 0,0"],
    "E": ["2,0 0,0 0,4 2,4", "0,2 1.6,2"],
    "H": ["0,0 0,4", "2,0 2,4", "0,2 2,2"],
    "L": ["0,4 0,0 2,0"],
    "M": ["0,0 0,4 1,2 2,4 2,0"],
    "N": ["0,0 0,4 2,0 2,4"],
    "z": ["0,2.6 2,2.6 0,0 2,0"],
    " ": [],
}


def lettering(text, height=3.4, stroke=0.65):
    """Text as one sketch, centered on the origin."""
    unit = height / 4
    step = 3.1 * unit
    left = -(step * len(text) - 1.1 * unit) / 2
    pieces = []
    for index, letter in enumerate(text):
        for line in LETTERS[letter]:
            points = [tuple(map(float, point.split(","))) for point in line.split()]
            points = [(left + index * step + x * unit, (y - 2) * unit) for x, y in points]
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                length = math.hypot(x1 - x0, y1 - y0)
                angle = math.degrees(math.atan2(y1 - y0, x1 - x0))
                bar = Rectangle(length, stroke)
                pieces.append(Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rot(0, 0, angle) * bar)
            pieces += [Pos(x, y) * Circle(stroke / 2) for x, y in points]
    return pieces[0].fuse(*pieces[1:]).clean()


def markings():
    """Logo and labels, 0.6 mm deep, to print in white or leave as a recess."""
    logo = Compound(children=[shape for shape in import_svg(LOGO) if shape.faces()])
    logo = scale(logo, 44 / logo.bounding_box().size.X)
    center = logo.bounding_box().center()
    top = [Pos(55 - center.X, 74 - center.Y) * logo]
    solids = [Pos(0, 0, LID_TOP - 0.6) * extrude(mark, 0.6) for mark in top]

    def front(text, x, z):
        # Stand the text up on the front wall, facing out.
        return Pos(x, FRONT + 0.6, z) * Rot(90) * extrude(lettering(text), 0.6)

    airband, _ = parts.deck_part("J2")
    adsb, _ = parts.deck_part("J3")
    solids.append(front("118-137 MHz", airband, SPLIT + 10))
    solids.append(front("1090 MHz", adsb, SPLIT + 10))
    solids.append(front("HANDHELD", parts.JACK[0], parts.JACK[1] - 11.5))
    return Compound(children=[solid for shape in solids for solid in shape.solids()])


def contents():
    """Everything in the case as (group, name): (material, shape)."""
    found = {}
    for group, pieces in (
        ("carrier", parts.carrier()),
        ("ssd", parts.ssd()),
        ("carrier", {f"wifi-{name}": piece for name, piece in parts.wifi().items()}),
        ("cover", {f"jack-{name}": piece for name, piece in parts.jack().items()}),
        ("deck", parts.deck()),
    ):
        for name, piece in pieces.items():
            found[(group, name)] = piece
    return found


def envelopes():
    everything = {f"{g} {n}": shape for (g, n), (_, shape) in contents().items()}
    everything["deck board"] = parts.deck_board()
    fan_x, fan_y = parts.fan_position()
    everything["tallest heatsink"] = block(
        fan_x - 29.5, fan_y - 19.5, fan_x + 29.5, fan_y + 19.5, TOP_FACE + 12, parts.HEATSINK_TOP
    )
    return everything


def check():
    problems = []
    pieces = {"tray": tray(), "cover": cover()}
    inside = envelopes()
    for name, piece in pieces.items():
        hits = [other for other, shape in inside.items() if volume(piece & shape) > 0.01]
        report(problems, not hits, f"the {name} touches nothing inside", ", ".join(hits))
    report(
        problems, volume(pieces["tray"] & pieces["cover"]) < 0.01, "tray and cover do not overlap"
    )

    # A cutter that runs too far shows up as a gap in the solid strip under the front vents.
    strip = block(26, FRONT, 105, FRONT + WALL - 0.7, SPLIT + 14, TOP_FACE + 4)
    missing = volume(strip) - volume(strip & pieces["cover"])
    report(
        problems, missing < 0.01, "the cover's front wall has no stray cuts", f"{missing:.1f} mm3"
    )

    # Boards and parts against each other. Parts that belong together are left out.
    names = list(inside)
    hits = []
    for index, first in enumerate(names):
        for second in names[index + 1 :]:
            if related(first, second):
                continue
            if volume(inside[first] & inside[second]) > 0.01:
                hits.append(f"{first} / {second}")
    report(problems, not hits, "nothing inside collides", "; ".join(hits))

    for name, shape in pieces.items():
        whole = len(shape.solids()) == 1 and shape.is_valid
        report(problems, whole, f"the {name} is one valid solid", str(len(shape.solids())))
        saved = CASE / f"{name}.step"
        current = saved.exists() and same(import_step(saved), shape)
        report(problems, current, f"{saved.relative_to(ROOT)} matches this script", "run make case")
    size = Compound(children=list(pieces.values())).bounding_box().size
    print(f"Case size {size.X:.1f} x {size.Y:.1f} x {size.Z:.1f} mm")
    return not problems


MATED = [("displayport", "displayport-tongue"), ("ssd-socket", "ssd board")]
MATED += [("wifi-socket", "wifi-board")]


def related(first, second):
    module = ("module", "module-plate", "heatsink", "fan", "socket", "tallest heatsink")
    short = [name.removeprefix("carrier ") for name in (first, second)]
    if all(name in module for name in short):
        return True
    if tuple(short) in MATED:
        return True
    return first.split()[0] == second.split()[0] and first.split()[0] in ("ssd", "cover", "deck")


def report(problems, good, text, detail=""):
    print(f"{'ok  ' if good else 'FAIL'} {text}{'' if good else ': ' + detail}")
    if not good:
        problems.append(text)


def volume(shape):
    return 0 if shape is None else sum(solid.volume for solid in shape.solids())


def same(a, b):
    first, second = a.bounding_box(), b.bounding_box()
    return (
        abs(volume(a) - volume(b)) < 0.5
        and (first.min - second.min).length < 0.01
        and (first.max - second.max).length < 0.01
        and len(a.faces()) == len(b.faces())
    )


def write():
    CASE.mkdir(exist_ok=True)
    PICTURE_PARTS.mkdir(parents=True, exist_ok=True)
    for old in PICTURE_PARTS.glob("*.stl"):
        old.unlink()
    pieces = {"tray": tray(), "cover": cover(), "cover-markings": markings()}
    for name, shape in pieces.items():
        if name != "cover-markings":
            export_step(shape, CASE / f"{name}.step", timestamp="2026-12-24T00:00:00")
        # The cover prints upside down.
        flat = shape if name == "tray" else Rot(180) * Pos(0, 0, -LID_TOP) * shape
        export_stl(flat, CASE / f"{name}.stl", tolerance=0.05, angular_tolerance=0.2)

    shown = {
        ("tray", "tray"): ("case_plastic", pieces["tray"]),
        ("cover", "cover"): ("case_plastic", pieces["cover"]),
        ("cover", "markings"): ("white_plastic", pieces["cover-markings"]),
        ("cover", "screws"): ("steel", side_screws()),
    }
    shown |= contents()
    for (group, name), (material, shape) in shown.items():
        export_stl(
            shape,
            PICTURE_PARTS / f"{group}__{name}__{material}.stl",
            tolerance=0.05,
            angular_tolerance=0.2,
        )
    # KiCad's model of the deck: turned over, with its top face at DECK_FACE.
    corner = (*parts.on_deck(0, 0), DECK_FACE + parts.THICKNESS)
    (PICTURE_PARTS.parent / "deck-corner.txt").write_text(" ".join(map(str, corner)))


def side_screws():
    head = Cylinder(2.85, 1.9, align=LOW) - Pos(0, 0, 1) * extrude(RegularPolygon(1.1, 6), 2)
    heads = []
    for y in TAB_YS:
        heads.append(Pos(LEFT, y, TAB_SCREW_Z) * Rot(0, -90) * head)
        heads.append(Pos(RIGHT, y, TAB_SCREW_Z) * Rot(0, 90) * head)
    return Compound(children=heads)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("write", "check"))
    if parser.parse_args().action == "write":
        write()
        return 0
    return 0 if check() else 1


if __name__ == "__main__":
    sys.exit(main())
