"""The printed case: a base and a lid around the board, held by four screws from the back.

    make case          write hardware/case/
    make check-case    check that the board fits, and that hardware/case/ is up to date

Positions of connectors, holes, lights and the button come from layout.py.

Axes in mm: x to the right and y up as you look at the front of the board, so y is minus the y in
layout.py. z goes from the back of the case to its front.
"""

import sys
from pathlib import Path

import layout
from build123d import (
    Axis,
    Box,
    Circle,
    Compound,
    Cylinder,
    Plane,
    Pos,
    RectangleRounded,
    Rot,
    Spline,
    chamfer,
    export_step,
    export_stl,
    extrude,
    import_step,
    import_svg,
    scale,
    sweep,
)
from parts import HARDWARE_DIR

CASE = HARDWARE_DIR / "case"
PICTURE_PARTS = Path("build/case")

WALL = 2.0
BOARD_BACK = 4.5
BOARD_FRONT = BOARD_BACK + 1.6
ROOF = BOARD_FRONT + 8  # inside of the lid
HEIGHT = ROOF + WALL
# The room inside. The main controller hangs over the board's bottom edge.
LEFT, RIGHT = -1.8, layout.BOARD_WIDTH + 1.8
TOP, BOTTOM = 1.8 - layout.BOARD_TOP, -89.0

SMA_AXIS = BOARD_BACK + 2.1  # from KiCad's model of the Samtec connector
SPLIT = SMA_AXIS  # base and lid meet at the middle of the antenna connectors
LIP, LIP_HEIGHT, LIP_GAP = 1.2, 1.5, 0.2

# M2.5 x 10 screws that cut their own thread and go through the board's holes.
SCREWS = [(x, -y) for x, y in layout.MOUNTING_HOLES.values()]
SCREW_LENGTH, SCREW_SEAT = 10.0, 2.2
SCREW_HOLE, THREAD_HOLE, HEAD_HOLE = 1.4, 1.05, 2.8  # radius

BUTTON_HEIGHT = 1.5  # XKB TS-1187A-B-A-B
LIGHTS = ("D31", "D32", "D33", "D34")


def block(x0, x1, y0, y1, z0, z1):
    middle = Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return middle * Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))


def tube(x, y, z0, z1, radius):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(radius, z1 - z0)


def across(x0, x1, y, z, radius):
    """A cylinder along x."""
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90) * Cylinder(radius, abs(x1 - x0))


def along(x, y0, y1, z, radius):
    """A cylinder along y."""
    return Pos(x, (y0 + y1) / 2, z) * Rot(90) * Cylinder(radius, abs(y1 - y0))


def at(ref):
    place = layout.PLACEMENTS[ref]
    return place.x, -place.y


def slab(z0, z1, inset, radius=6):
    """The case's outline, `inset` mm inside its outer face."""
    width = RIGHT - LEFT + 2 * (WALL - inset)
    height = TOP - BOTTOM + 2 * (WALL - inset)
    outline = RectangleRounded(width, height, radius - inset)
    return Pos((LEFT + RIGHT) / 2, (TOP + BOTTOM) / 2, z0) * extrude(outline, z1 - z0)


def openings():
    """Holes in the side walls, cut out of both halves."""
    cuts = []
    for ref, inside, outside in (("J3", LEFT, LEFT - WALL), ("J2", RIGHT, RIGHT + WALL)):
        way = 1 if outside > inside else -1
        _, y = at(ref)
        cuts.append(across(inside - 3 * way, outside + way, y, SMA_AXIS, 3.5))
        # A recess, so that an antenna screws on fully.
        cuts.append(across(outside - way, outside + way, y, SMA_AXIS, 5.5))
        # The lip makes room for the connector's square body.
        cuts.append(block(inside, inside - 3 * way, y - 4.5, y + 4.5, WALL, ROOF))
    x, _ = at("J4")
    cuts.append(along(x, TOP - 3, TOP + WALL + 1, SMA_AXIS, 3.5))
    cuts.append(along(x, TOP + WALL - 1, TOP + WALL + 1, SMA_AXIS, 5.5))
    cuts.append(block(x - 4.5, x + 4.5, TOP - 3, TOP, WALL, ROOF))
    # Large enough for the plastic of a USB-C plug, 12.35 x 6.5 mm at most.
    _, y = at("J1")
    z = BOARD_FRONT + 1.6
    cuts.append(block(RIGHT - 3, RIGHT + WALL + 1, y - 6.7, y + 6.7, z - 3.6, z + 3.6))
    return cuts


def base():
    body = slab(0, SPLIT, 0)
    body = chamfer(body.faces().sort_by(Axis.Z)[0].edges(), 1.0)
    body += slab(SPLIT, SPLIT + LIP_HEIGHT, WALL + LIP_GAP)
    body -= slab(WALL, HEIGHT, WALL + LIP, 4)  # tight corners, as the board's are square
    for x, y in SCREWS:
        body += tube(x, y, WALL, 3.4, 4.2) & slab(0, HEIGHT, 0.5)
        body += tube(x, y, WALL, BOARD_BACK, 2.9)
        body -= tube(x, y, -1, HEIGHT, SCREW_HOLE)
        body -= tube(x, y, -1, SCREW_SEAT, HEAD_HOLE)
    body += tube(3.0, -78.0, WALL, BOARD_BACK, 2.0)  # the board's corner without a screw
    for i in range(5):  # air
        body -= block(20, 44, -36 - 6 * i, -34 - 6 * i, -1, WALL + 1)
    for cut in openings():
        body -= cut
    return body


def logo():
    art = Compound(children=list(import_svg(HARDWARE_DIR / "skywatch-logo.svg")))
    art = scale(art, 34 / art.bounding_box().size.X)
    middle = art.bounding_box().center()
    return Pos(layout.BOARD_WIDTH / 2 - middle.X, -20 - middle.Y, HEIGHT - 0.5) * art


def lid():
    body = slab(SPLIT, HEIGHT, 0)
    body = chamfer(body.faces().sort_by(Axis.Z)[-1].edges(), 1.0)
    body -= slab(SPLIT - 1, ROOF, WALL)
    for x, y in SCREWS:
        body += tube(x, y, BOARD_FRONT, ROOF, 2.9)
        body -= tube(x, y, 0, SCREW_SEAT + SCREW_LENGTH + 1, THREAD_HOLE)
    for ref in LIGHTS:
        x, y = at(ref)
        body += tube(x, y, BOARD_FRONT + 1.5, ROOF, 2.2)
        body -= tube(x, y, 0, HEIGHT + 1, 1.2)
    # The button is a tongue in the lid that bends, with a pin down to the switch.
    x, y = at("SW2")
    tongue = block(x - 4.5, x + 4.5, y, y + 17, 0, HEIGHT + 1) + tube(x, y, 0, HEIGHT + 1, 4.5)
    slot = block(x - 5.2, x + 5.2, y, y + 17, ROOF - 1, HEIGHT + 1)
    slot += tube(x, y, ROOF - 1, HEIGHT + 1, 5.2)
    body -= slot - tongue
    body -= block(x - 4.5, x + 4.5, y + 7, y + 17, ROOF - 1, ROOF + 0.8)  # thinner, so it bends
    body += tube(x, y, BOARD_FRONT + BUTTON_HEIGHT + 0.3, ROOF, 1.6)

    for letter in logo().faces():
        body -= extrude(letter, 1, dir=(0, 0, 1))
    for cut in openings():
        body -= cut
    return body


def board_parts():
    """Boxes around the board and its taller parts. Heights are from KiCad's models or, where it
    has none, from data sheets. The two marked ones are allowances."""
    edge = layout.BOARD_WIDTH
    board = block(0, edge, -layout.BOARD_TOP, -layout.BOARD_BOTTOM, BOARD_BACK, BOARD_FRONT)
    for x, y in layout.MOUNTING_HOLES.values():
        board -= tube(x, -y, 0, HEIGHT, 1.35)
    parts = {"board": board}

    def box(name, x0, x1, y0, y1, height):
        parts[name] = block(x0, x1, -y0, -y1, BOARD_FRONT, BOARD_FRONT + height)

    box("U40", 1, 19, 61.5, 87.0, 3.1)
    box("U41", 10.6, 29.6, -0.25, 21.0, 3.3)
    box("U41 plug and cable", 10.6, 29.6, -6, 6, 5.0)  # allowance
    box("U24", 14.9, 29.7, 22.6, 46.4, 4.0)  # allowance
    box("SH1 with its cover", 30.6, 57.4, 5.4, 32.3, 5.6)
    x, y = at("SW2")
    box("SW2", x - 2.6, x + 2.6, -y - 2.6, -y + 2.6, BUTTON_HEIGHT)
    x, y = at("SW1")
    box("SW1", x - 2.6, x + 2.6, -y - 2.6, -y + 2.6, BUTTON_HEIGHT)
    _, y = at("J1")
    box("J1", 56.9, 64.8, -y - 4.5, -y + 4.5, 3.3)
    for ref in LIGHTS:
        x, y = at(ref)
        box(ref, x - 0.8, x + 0.8, -y - 0.4, -y + 0.4, 0.9)
    for ref, x0, x1, way in (("J3", -1.6, 3.8, -1), ("J2", 60.2, edge + 1.6, 1)):
        _, y = at(ref)
        parts[ref] = block(x0, x1, y - 3.2, y + 3.2, SMA_AXIS - 3.2, SMA_AXIS + 3.2)
        parts[ref] += across(
            x1 if way > 0 else x0, edge + 9.5 if way > 0 else -9.5, y, SMA_AXIS, 3.18
        )
    x, _ = at("J4")
    top = -layout.BOARD_TOP
    parts["J4"] = block(x - 3.2, x + 3.2, top - 3.8, top + 1.6, SMA_AXIS - 3.2, SMA_AXIS + 3.2)
    parts["J4"] += along(x, top + 1.6, top + 9.5, SMA_AXIS, 3.18)
    return parts


def check(pieces):
    failures = []
    for name, piece in pieces.items():
        if len(piece.solids()) != 1 or not piece.is_valid:
            failures.append(f"{name} is not one sound solid: {len(piece.solids())}")
        for part, solid in board_parts().items():
            overlap = piece & solid
            if overlap and overlap.volume > 0.01:
                failures.append(f"{name} cuts into {part}: {overlap.volume:.2f} mm3")
        saved = import_step(CASE / f"{name}.step")
        if abs(saved.volume - piece.volume) > 0.5:
            failures.append(f"hardware/case/{name}.step is out of date, run `make case`")
    overlap = pieces["base"] & pieces["lid"]
    if overlap and overlap.volume > 0.01:
        failures.append(f"base and lid overlap: {overlap.volume:.2f} mm3")
    return failures


def write(pieces):
    CASE.mkdir(exist_ok=True)
    PICTURE_PARTS.mkdir(parents=True, exist_ok=True)
    for name, shape in picture_parts().items():
        export_stl(shape, PICTURE_PARTS / f"{name}.stl", 0.02)
    for name, piece in pieces.items():
        export_step(piece, CASE / f"{name}.step")
        # Both lie on their outer face for printing.
        flat = Rot(180) * piece if name == "lid" else piece
        size = flat.bounding_box()
        export_stl(Pos(-size.min.X, -size.min.Y, -size.min.Z) * flat, CASE / f"{name}.stl", 0.05)
        export_stl(piece, PICTURE_PARTS / f"{name}.stl", 0.02)


def picture_parts():
    """Plain stand-ins for what KiCad's board model lacks. The place of the module's own antenna
    socket is a guess."""
    boxes = board_parts()
    metal = boxes["U41"] + boxes["U24"] + boxes["J1"] + boxes["SH1 with its cover"]
    x, y = at("J5")
    module = (26.0, -3.0, BOARD_FRONT + 3.3)
    metal += tube(*module[:2], module[2], module[2] + 1.6, 1.5)
    metal += tube(x, y, BOARD_FRONT + 1.0, BOARD_FRONT + 2.4, 1.5)
    ends = (*module[:2], module[2] + 1.0), (x, y, BOARD_FRONT + 1.8)
    path = Spline(ends[0], (20.5, -5.5, ends[0][2] + 0.4), (15.5, -1.0, ends[0][2]), ends[1])
    cable = sweep(Plane(path @ 0, z_dir=path % 0) * Circle(0.65), path=path)
    return {"metal": metal, "cable": cable}


def main():
    pieces = {"base": base(), "lid": lid()}
    if sys.argv[1:] == ["write"]:
        write(pieces)
    size = Compound(children=[pieces["base"], pieces["lid"]]).bounding_box().size
    print(f"Outside: {size.X:.1f} x {size.Y:.1f} x {size.Z:.1f} mm")
    print(f"Plastic: {sum(p.volume for p in pieces.values()) / 1000:.0f} cm3")
    failures = check(pieces)
    print("\n".join(failures) or "ok   everything fits")
    raise SystemExit(bool(failures))


if __name__ == "__main__":
    main()
