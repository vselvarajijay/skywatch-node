"""Exterior concept for the flat unit: Jetson carrier on the left, radio board on the right.

    BOARD=radio python3 scripts/flat_concept.py

Writes build/flat/parts/ for scripts/flat_render.py and checks that the housing clears its contents.
The Jetson side reuses the measured models in carrier_parts.py. The radio board and its receivers
are placeholder blocks: that board is not designed yet.

Axes: x to the right, y to the back, z up, in mm. Antennas are on the right end, ports at the back.
"""

import math
import sys
from pathlib import Path

import carrier_case
import carrier_parts as parts
from build123d import (
    Compound,
    Cylinder,
    Plane,
    Polygon,
    Pos,
    RegularPolygon,
    Rot,
    export_stl,
    import_svg,
    scale,
)
from build123d import extrude as extrude_along_normal
from carrier_parts import LOW, PORTS, block, tube

OUT = Path(__file__).resolve().parents[1] / "build/flat/parts"
DROP = 12.0 - parts.BOTTOM_FACE  # no radio deck under the carrier now, only the SSD
TOP_FACE = parts.TOP_FACE + DROP

LEFT, RIGHT = -8.0, 218.0
FRONT, REAR = -20.0, parts.BACK
HEIGHT = 54.0
SEAM = 6.0
RIB_DEPTH = 5.0
RADIO = (120.0, 2.0, 208.0, 86.0)
ANTENNAS = {"VOICE": 6.0, "ADS-B": 28.0, "DRONE": 50.0, "GPS": 72.0}
ANTENNA_Z = 19.0
JACK_X = 190.0
# Turn a flat outline to face the right end or the back, still reading left to right.
SIDEWAYS = Plane.YZ.location
BACKWARDS = Plane((0, 0, 0), x_dir=(-1, 0, 0), z_dir=(0, 1, 0)).location

carrier_case.LETTERS.update(
    {
        "B": ["0,0 0,4 1.5,4 2,3.5 2,2.5 1.5,2 0,2", "1.5,2 2,1.5 2,0.5 1.5,0 0,0"],
        "C": ["2,4 0,4 0,0 2,0"],
        "F": ["0,0 0,4 2,4", "0,2 1.6,2"],
        "G": ["2,4 0,4 0,0 2,0 2,2 1.1,2"],
        "I": ["1,0 1,4"],
        "O": ["0,0 2,0 2,4 0,4 0,0"],
        "P": ["0,0 0,4 2,4 2,2 0,2"],
        "R": ["0,0 0,4 2,4 2,2 0,2", "0.9,2 2,0"],
        "S": ["2,4 0,4 0,2 2,2 2,0 0,0"],
        "V": ["0,4 1,0 2,4"],
        "W": ["0,4 0.4,0 1,2.4 1.6,0 2,4"],
    }
)


def extrude(face, height):
    """Always upward. The library follows the outline's winding direction instead."""
    return extrude_along_normal(face, height, dir=(0, 0, 1))


def prism_x(points, x0, x1):
    """A profile in y and z, extruded along x."""
    return Pos(x0, 0, 0) * SIDEWAYS * extrude(Polygon(*points, align=None), x1 - x0)


def prism_y(points, y0, y1):
    """A profile in x and z, extruded along y."""
    return Pos(0, y1, 0) * Rot(90) * extrude(Polygon(*points, align=None), y1 - y0)


def side_profile(d=0.0):
    """Long slope at the front, short one at the back. `d` moves the slopes and the top inward."""
    return [
        (FRONT + d, -1),
        (FRONT + d, 27 - 0.45 * d),
        (-3 + 0.45 * d, HEIGHT - d),
        (REAR - 9, HEIGHT - d),
        (REAR, HEIGHT - 9 - d),
        (REAR, -1),
    ]


def outer():
    cut = 13
    plan = [
        (LEFT + cut, FRONT),
        (RIGHT - cut, FRONT),
        (RIGHT, FRONT + cut),
        (RIGHT, REAR - 6),
        (RIGHT - 6, REAR),
        (LEFT + 6, REAR),
        (LEFT, REAR - 6),
        (LEFT, FRONT + cut),
    ]
    ends = [
        (LEFT, 0),
        (LEFT, HEIGHT - 11),
        (LEFT + 11, HEIGHT),
        (RIGHT - 18, HEIGHT),
        (RIGHT, HEIGHT - 18),
        (RIGHT, 0),
    ]
    body = extrude(Polygon(*plan, align=None), HEIGHT)
    return body & prism_x(side_profile(), LEFT, RIGHT) & prism_y(ends, FRONT, REAR)


def grooves():
    """Channels that run over the top and down the front, leaving cooling ribs."""
    ring = prism_x(side_profile(-3), 0, 1) - prism_x(side_profile(RIB_DEPTH), -1, 2)
    ring &= block(-1, FRONT - 9, 2, REAR - 14, 11, HEIGHT + 9)
    return ring


def housing():
    body = outer()
    # Two rooms with a metal wall between them. The wall has one window for the plug-in connector.
    roof = RIB_DEPTH + 3
    room = prism_x(side_profile(roof), LEFT + 4, RIGHT - 4) & block(
        -999, -999, 999, REAR - 1.7, 3, 999
    )
    corner = [(LEFT + 4, -1), (LEFT + 4, HEIGHT - 16), (LEFT + 12, HEIGHT), (RIGHT - 24, HEIGHT)]
    corner += [(RIGHT - 4, HEIGHT - 20), (RIGHT - 4, -1)]
    room &= prism_y(corner, FRONT, REAR)
    room -= block(112.5, -99, 116.5, 99, 0, 99)
    for x0, x1, y in ((LEFT, LEFT + 17, FRONT), (RIGHT - 17, RIGHT, FRONT)):
        room -= block(x0, y, x1, y + 17, 0, 99)
    body -= room
    body -= block(112, 40, 117, 68, TOP_FACE - 4, TOP_FACE + 9)

    fan_x, fan_y = parts.fan_position()
    ring = grooves()
    count, pitch, width = 14, 7.4, 4.4
    first = 7.0
    for index in range(count):
        x = first + index * pitch
        channel = Pos(x, 0, 0) * scale(ring, (width, 1, 1))
        body -= channel
        # Air in above the fan, and out through the front.
        half = math.sqrt(max(0, 21**2 - (x + width / 2 - fan_x) ** 2))
        if half > 4:
            body -= block(x + 0.6, fan_y - half, x + width - 0.6, fan_y + half, 40, 99)
        if 8 < x < 104:
            body -= block(x + 0.6, FRONT - 1, x + width - 0.6, FRONT + 9, 13, 25)
    # Exhaust on the left end.
    for index in range(6):
        y = 20 + index * 9
        slot = Polygon((0, 15), (4, 15), (9, 33), (5, 33), align=None)
        body -= Pos(LEFT - 1, y, 0) * SIDEWAYS * extrude(slot, 6)

    for x0, x1, height in PORTS.values():
        body -= block(x0 - 0.5, REAR - 3, x1 + 0.5, REAR + 1, TOP_FACE - 0.5, TOP_FACE + height + 1)

    # A shallow armor panel on the radio side, with cut corners.
    panel = [(121, 13), (131, 3), (195, 3), (195, 66), (183, 78), (121, 78)]
    body -= Pos(0, 0, HEIGHT - 1.4) * extrude(Polygon(*panel, align=None), 5)
    for x, y in PANEL_BOLTS:
        body -= tube(x, y, HEIGHT - 4.4, 99, 3.1)

    # Antenna bay in the right end, the handheld jack and the status light.
    bay = [(0, 9), (77, 9), (81, 13), (81, 30), (0, 30), (-3, 27), (-3, 12)]
    body -= prism_x(bay, RIGHT - 1.5, RIGHT + 5)
    for y in ANTENNAS.values():
        body -= Pos(RIGHT, y, ANTENNA_Z) * Rot(0, 90) * Cylinder(3.4, 20)
    for x in WIFI:
        body -= Pos(x, REAR, ANTENNA_Z) * Rot(90) * Cylinder(3.4, 12)
    body -= Pos(JACK_X, FRONT, 16.5) * Rot(90) * Cylinder(5.7, 24)
    body -= status_light(0.0)
    # Shadow line where the base meets the shell.
    line = extrude(Polygon((-300, -300), (500, -300), (500, 400), (-300, 400), align=None), 1.2)
    body -= Pos(0, 0, SEAM) * line - inset_block(1.2)
    return body


PANEL_BOLTS = [(127, 72), (189, 9), (131, 12), (180, 72)]
WIFI = (150.0, 172.0)


def inset_block(d):
    """The base outline moved inward by `d`, for the shadow line."""
    cut = 13 + 0.4 * d
    x0, x1, y0, y1 = LEFT + d, RIGHT - d, FRONT + d, REAR - d
    plan = [(x0 + cut, y0), (x1 - cut, y0), (x1, y0 + cut), (x1, y1 - 6), (x1 - 6, y1)]
    plan += [(x0 + 6, y1), (x0, y1 - 6), (x0, y0 + cut)]
    return extrude(Polygon(*plan, align=None), 60)


def status_light(shrink=0.15):
    z0, z1 = 20.5 + shrink, 22.5 - shrink
    points = [(124 + shrink, z0), (160, z0), (162 - shrink, z1), (126, z1)]
    return prism_y(points, FRONT, FRONT + 1.2)


def lid_bolts():
    head = Cylinder(2.8, 2.6, align=LOW) - Pos(0, 0, 1.2) * extrude(RegularPolygon(1.4, 6), 3)
    return Compound(children=[Pos(x, y, HEIGHT - 4.4) * head for x, y in PANEL_BOLTS])


def connector(length=9.5):
    """An SMA jack that points along z, with a hint of its thread."""
    body = extrude(RegularPolygon(4.6, 6), 2) + Cylinder(3.0, length, align=LOW)
    for index in range(6):
        body += Pos(0, 0, 3 + index) * Cylinder(3.18, 0.5, align=LOW)
    return body - Pos(0, 0, length - 4) * Cylinder(2.2, 9, align=LOW)


def antenna_jacks():
    wall = RIGHT - 1.5
    jacks = [Pos(wall, y, ANTENNA_Z) * Rot(0, 90) * connector() for y in ANTENNAS.values()]
    jacks += [Pos(x, REAR, ANTENNA_Z) * Rot(-90) * connector() for x in WIFI]
    pins = [Pos(wall, y, ANTENNA_Z) * Rot(0, 90) * Cylinder(0.6, 8) for y in ANTENNAS.values()]
    return Compound(children=jacks + pins)


def markings():
    logo = Compound(children=[s for s in import_svg(carrier_case.LOGO) if s.faces()])
    logo = scale(logo, 34 / logo.bounding_box().size.X)
    center = logo.bounding_box().center()
    solids = [Pos(160 - center.X, 11 - center.Y, HEIGHT - 1.4) * extrude(logo, 0.15)]
    for text, y in ANTENNAS.items():
        label = extrude(carrier_case.lettering(text, 2.6, 0.5), 0.15)
        solids.append(Pos(RIGHT - 1.5, y, 26.8) * SIDEWAYS * label)
    label = extrude(carrier_case.lettering("HANDHELD", 2.6, 0.5), 0.15)
    solids.append(Pos(168, FRONT, 12) * Rot(90) * label)
    label = extrude(carrier_case.lettering("WI-FI", 2.6, 0.5), 0.15)
    solids.append(Pos(161, REAR, 28) * BACKWARDS * label)
    return Compound(children=[one for shape in solids for one in shape.solids()])


def radio_side():
    """Placeholders sized for the receivers under consideration, in their own shield cans."""
    x0, y0, x1, y1 = RADIO
    z = TOP_FACE
    cans = [(154, 4, 204, 24), (154, 28, 204, 48), (170, 53, 204, 67), (170, 71, 204, 84)]
    lids = [block(a, b, c, d, z, z + 7) for a, b, c, d in cans]
    chips = [(130, 14, 142, 26), (130, 34, 138, 42), (152, 56, 164, 76), (130, 72, 146, 82)]
    return {
        "board": ("black_board", block(x0, y0, x1, y1, z - 1.6, z)),
        "cans": ("steel", Compound(children=lids)),
        "chips": ("black_plastic", Compound(children=[block(*c, z, z + 1.6) for c in chips])),
        "plug": ("black_plastic", block(106, 42, 126, 66, z + 0.2, z + 7)),
    }


def contents():
    skip = ("stack-socket", "stack-socket-pins", "spacers")
    found = {}
    for pieces in (parts.carrier(), {f"ssd-{n}": p for n, p in parts.ssd().items()}):
        for name, (finish, shape) in pieces.items():
            if name not in skip:
                found[f"jetson__{name}"] = (finish, Pos(0, 0, DROP) * shape)
    for name, (finish, shape) in parts.wifi().items():
        found[f"jetson__wifi-{name}"] = (finish, Pos(0, 0, DROP) * shape)
    for name, piece in radio_side().items():
        found[f"radio__{name}"] = piece
    return found


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.stl"):
        old.unlink()
    shell = housing()
    inside = contents()
    hits = [n for n, (_, s) in inside.items() if carrier_case.volume(shell & s) > 0.01]
    print("housing touches:", ", ".join(hits) or "nothing inside")
    print("housing solids:", len(shell.solids()), "valid:", shell.is_valid)
    size = shell.bounding_box().size
    print(f"size {size.X:.0f} x {size.Y:.0f} x {size.Z:.0f} mm")

    slab = block(-300, -300, 500, 400, -5, SEAM + 0.6)
    x, z = parts.JACK
    jack = Pos(JACK_X - x, FRONT + 3.1, 16.5 - z)
    shown = {
        "base__base": ("housing", shell & slab),
        "shell__shell": ("housing", shell - slab),
        "shell__bolts": ("dark_steel", lid_bolts()),
        "shell__markings": ("white_plastic", markings()),
        "shell__light": ("light", status_light()),
        "radio__antennas": ("gold", antenna_jacks()),
    }
    for name, (finish, shape) in parts.jack().items():
        finish = "dark_steel" if finish == "steel" else finish
        shown[f"shell__jack-{name}"] = (finish, jack * shape)
    for name, (finish, shape) in (shown | inside).items():
        export_stl(shape, OUT / f"{name}__{finish}.stl", tolerance=0.05, angular_tolerance=0.2)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
