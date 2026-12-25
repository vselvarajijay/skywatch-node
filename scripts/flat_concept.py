"""Exterior concept for the flat unit: Jetson carrier on the left, radio board on the right.

    BOARD=radio python3 scripts/flat_concept.py

Writes build/flat/parts/ for scripts/flat_render.py and checks that the housing clears its contents.
The Jetson side reuses the measured models in carrier_parts.py. The radio board and its receivers
are placeholder blocks: that board is not designed yet.

The box hangs on a wall: its underside is against the wall and the antennas point up.

Axes, with the box lying down: x to the right, y to the back, z up, in mm. Antennas are on the
right end, service ports at the back, the network jack in a pocket in the underside.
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
    Sphere,
    export_stl,
    import_svg,
    scale,
)
from build123d import extrude as extrude_along_normal
from carrier_parts import LOW, PORTS, block

OUT = Path(__file__).resolve().parents[1] / "build/flat/parts"
DROP = 12.0 - parts.BOTTOM_FACE  # no radio deck under the carrier now, only the SSD
TOP_FACE = parts.TOP_FACE + DROP

LEFT, RIGHT = -8.0, 218.0
FRONT, REAR = -29.0, parts.BACK + 3.0  # ports sit 3 mm deep, behind the plate
HEIGHT = 38.0  # the room inside is sized for a flat top at this height
CREST = 45.0  # the top folds along a diagonal crease and falls away on both sides
CREASE = (16.0, REAR, 150.0, FRONT)
FALL = 4.0  # degrees
SEAM = 6.0
RIB_DEPTH = 4.0
RIB_PITCH = 8.4
RIB_WIDTH = 4.2
ROOF = RIB_DEPTH + 2.5
CORNER = 22.0
JACK = (88.0, -18.1, 109.0, -1.6)  # network jack, on the Jetson side of the inner wall
JACK_Z = (3.0, 16.4)
POCKET = block(34, JACK[1], JACK[0], JACK[3], -1, 17)  # the plug lies flat in here
CABLE = block(LEFT - 1, -9.2, 35, -1.7, -1, 7.5)  # and its cable leaves at the bottom edge
KEYHOLES = [(186.0, 14.0), (186.0, 74.0)]
RADIO = (120.0, 2.0, 208.0, 86.0)
ANTENNAS = ["VOICE", "ADS-B", "DRONE", "GPS", "WI-FI", "WI-FI"]  # from front to back
ANTENNA_Y = [5.0 + 15 * index for index in range(len(ANTENNAS))]
ANTENNA_Z = 15.0
PLATE = (25.0, 122.0, 8.4, 31.6)
# Turn a flat outline to face the right end, still reading left to right.
SIDEWAYS = Plane.YZ.location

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


def side_profile(d=0.0, height=HEIGHT):
    """A wedge with an undercut chin. `d` moves the slope and the top inward."""
    run, rise = 30.0, height - 11
    drop = d * math.hypot(run, rise) / run  # moves the slope by `d`, measured square to it
    return [
        (FRONT + 7, 0),
        (FRONT, SEAM),
        (FRONT, 11 - drop),
        (FRONT + run + (drop - d) * run / rise, height - d),
        (REAR - 5, height - d),
        (REAR, height - 5 - d),
        (REAR, 0),
    ]


def outline(d=0.0):
    """The housing from above, moved inward by `d`."""
    x0, x1, y0, y1 = LEFT + d, RIGHT - d, FRONT + d, REAR - d
    front, back = CORNER - 0.586 * d, 6 - 0.586 * d
    points = [(x0 + front, y0), (x1 - front, y0), (x1, y0 + front), (x1, y1 - back)]
    points += [(x1 - back, y1), (x0 + back, y1), (x0, y1 - back), (x0, y0 + front)]
    return extrude(Polygon(*points, align=None), HEIGHT + 20)


def outer():
    ends = [(LEFT + 5, 0), (LEFT, SEAM), (LEFT, CREST - 9), (LEFT + 14, CREST)]
    ends += [(RIGHT - 16, CREST), (RIGHT, CREST - 10), (RIGHT, SEAM), (RIGHT - 5, 0)]
    body = outline() & prism_x(side_profile(0, CREST), LEFT, RIGHT) & prism_y(ends, FRONT, REAR)
    x0, y0, x1, y1 = CREASE
    fold = Pos(x0, y0, CREST) * Rot(0, 0, math.degrees(math.atan2(y1 - y0, x1 - x0)))
    body -= fold * Rot(-FALL) * block(-300, 0, 500, 300, 0, 90)
    return body - fold * Rot(FALL) * block(-300, -300, 500, 0, 0, 90)


def beside_crease(distance, width):
    """A tall wall that runs along the crease, moved toward the front left by `distance`."""
    x0, y0, x1, y1 = CREASE
    turn = Rot(0, 0, math.degrees(math.atan2(y1 - y0, x1 - x0)))
    low = -distance - width / 2
    return Pos(x0, y0) * turn * block(-300, low, 500, low + width, 0, 99)


def sunk(plan, body, depth):
    """The part of `body` under a plan shape, from its surface down to `depth`."""
    return (plan & body) - Pos(0, 0, -depth) * body


def ribs(body):
    """Channels along the crease, over the Jetson. What is left between them is the ribs."""
    area = block(LEFT + 20, FRONT, RIGHT, REAR - 11, 13, 99)
    channels = [
        sunk(beside_crease(9 + RIB_PITCH * index, RIB_WIDTH) & area, body, RIB_DEPTH)
        for index in range(9)
    ]
    return [channel for channel in channels if channel.volume > 60]


def housing():
    body = outer()
    # Two rooms with a metal wall between them. The wall has one window for the plug-in connector.
    # The wall is thinner behind the ports, so that plugs reach them.
    plan = outline(3.5) + block(-1, 60, 111, parts.BACK - 1.7, 0, HEIGHT + 20)
    room = prism_x(side_profile(ROOF), LEFT, RIGHT) & plan
    room &= block(-999, FRONT + 5, 999, parts.BACK - 1.7, 3, 999)
    ends = [(LEFT + 4, 0), (LEFT + 4, 26), (LEFT + 12, 32), (RIGHT - 18, 32), (RIGHT - 5, 24)]
    room &= prism_y([*ends, (RIGHT - 5, 0)], FRONT, REAR)
    room -= block(112.5, -99, 116.5, 99, 0, 99)
    # The housing is the heatsink: this pedestal presses on the module's heat spreader.
    room -= block(*SPREADER, SPREADER_TOP, 99)
    room -= block(32, -99, JACK[0], JACK[3] + 1.4, 0, 18.5) + block(LEFT, -99, 35, -0.3, 0, 9)
    for x, y in KEYHOLES:
        room -= block(x - 9, y - 8, x + 15, y + 8, 0, 7.5)
    body -= room
    body -= POCKET + CABLE + block(*(JACK[0], JACK[1] - 0.2, JACK[2] + 0.2, JACK[3] + 0.2), 3, 16.6)
    for x, y in KEYHOLES:
        body -= keyhole(x, y)
    body -= block(112, 40, 117, 68, TOP_FACE - 4, TOP_FACE + 9)

    for channel in ribs(outer()):
        body -= channel
    body -= markings(0.4, 0.6)

    body -= plate_outline(parts.BACK, REAR + 1)
    for name, (x0, x1, height) in PORTS.items():
        x0, x1 = (x + SHIFT.get(name, 0) for x in (x0, x1))
        if name != "ethernet":
            body -= block(
                x0 - 0.5, parts.BACK - 6, x1 + 0.5, REAR, TOP_FACE - 0.5, TOP_FACE + height + 1
            )
    for x, z in PLATE_SCREWS:
        body -= Pos(x, REAR, z) * Rot(90) * Cylinder(1.25, 14)

    # Antenna bay in the right end, the status dots and the button.
    bay = [(3, 8), (82, 8), (86, 12), (86, 26), (-1, 26), (-1, 12)]
    body -= prism_x(bay, RIGHT - 1.5, RIGHT + 5)
    for y in ANTENNA_Y:
        body -= Pos(RIGHT, y, ANTENNA_Z) * Rot(0, 90) * Cylinder(3.4, 20)
    body -= indicators()
    body -= on_slope(BUTTON_X, ROW) * Cylinder(4.3, 3)
    # Shadow line where the base meets the shell.
    line = extrude(Polygon((-300, -300), (500, -300), (500, 400), (-300, 400), align=None), 1.2)
    body -= Pos(0, 0, SEAM) * line - outline(1.2)
    return body


PLATE_SCREWS = [(29.0, 12.0), (29.0, 28.4), (118.5, 12.0), (118.5, 28.4), (72, 29.4)]
SHIFT = {"power-jack": 18.0}  # sideways, from its place on the stacked carrier


def plate_outline(y0, y1, gap=0.0):
    x0, x1, z0, z1 = PLATE[0] + gap, PLATE[1] - gap, PLATE[2] + gap, PLATE[3] - gap
    points = [(x0 + 4, z0), (x1 - 4, z0), (x1, z0 + 4), (x1, z1 - 4), (x1 - 4, z1), (x0 + 4, z1)]
    return prism_y([*points, (x0, z1 - 4), (x0, z0 + 4)], y0, y1)


def plate():
    """Covers every port except Ethernet. It sits on a gasket and flush with the back."""
    cover = plate_outline(REAR - 2.4, REAR, 0.15)
    for x, z in PLATE_SCREWS:
        cover -= Pos(x, REAR, z) * Rot(90) * Cylinder(2.7, 3)
    return cover


def plate_screws():
    head = Cylinder(2.5, 1.4, align=LOW) - Pos(0, 0, 0.6) * extrude(RegularPolygon(1.2, 6), 3)
    screws = [Pos(x, REAR - 1.5, z) * Rot(-90) * head for x, z in PLATE_SCREWS]
    return Compound(children=screws)


SPREADER = (42.5, 4.0, 102.0, 38.0)
SPREADER_TOP = TOP_FACE + 11.1  # module heat spreader at 10.6 mm, then a 0.5 mm thermal pad


# One row on the front slope: the button, then the dots.
BUTTON_X = 165.0
DOTS = (175.0, 181.0, 187.0, 193.0)
ROW = 0.3


def on_slope(x, along):
    """A place on the front slope, facing out. `along` runs from 0 at the bottom to 1 at the top."""
    run, rise = 30.0, CREST - 11
    tilt = Rot(math.degrees(math.atan2(rise, run)))
    return Pos(x, FRONT + along * run, 11 + along * rise) * tilt


def indicators():
    """Four status dots on the front slope: power, network, receiving and processing."""
    dots = [on_slope(x, ROW) * Cylinder(0.9, 1.2) for x in DOTS]
    return Compound(children=dots) & outer()


def button():
    """Power and restart button. It sits below the surface so that a bump does not press it."""
    cap = Pos(0, 0, -0.9) * Cylinder(4.0, 1.2) - Pos(0, 0, 19.3) * Sphere(20)
    return on_slope(BUTTON_X, ROW) * cap


def connector(length=9.5):
    """An SMA jack that points along z, with a hint of its thread."""
    body = extrude(RegularPolygon(4.6, 6), 2) + Cylinder(3.0, length, align=LOW)
    for index in range(6):
        body += Pos(0, 0, 3 + index) * Cylinder(3.18, 0.5, align=LOW)
    return body - Pos(0, 0, length - 4) * Cylinder(2.2, 9, align=LOW)


def keyhole(x, y):
    """Fits over a screw head up to 8.5 mm wide. The box then slides down and the slot holds it."""
    slot = block(x, y - 2.3, x + 10, y + 2.3, -1, 6) + Pos(x + 10, y, -1) * Cylinder(
        2.3, 7, align=LOW
    )
    behind = block(x, y - 4.5, x + 10, y + 4.5, 2.4, 6)
    behind += Pos(x + 10, y, 2.4) * Cylinder(4.5, 3.6, align=LOW)
    return slot + behind + Pos(x, y, -1) * Cylinder(4.6, 7, align=LOW)


def network_jack():
    """A standard Ethernet jack that faces the bottom edge, with its latch toward the wall."""
    x0, y0, x1, y1 = JACK
    z0, z1 = JACK_Z
    middle = (y0 + y1) / 2
    hole = block(x0 - 1, middle - 6, x0 + 13, middle + 6, z0 + 4, z0 + 11.4)
    hole += block(x0 - 1, middle - 3.2, x0 + 13, middle + 3.2, z0 + 1.2, z0 + 4.1)
    contacts = [
        block(x0 + 1, middle - 3.7 + 1.02 * n, x0 + 11, middle - 3.4 + 1.02 * n, z0 + 10, z0 + 11)
        for n in range(8)
    ]
    return {
        "body": ("steel", block(x0, y0, x1, y1, z0, z1) - hole),
        "contacts": ("gold", Compound(children=contacts)),
    }


def antenna_jacks():
    wall = RIGHT - 1.5
    jacks = [Pos(wall, y, ANTENNA_Z) * Rot(0, 90) * connector() for y in ANTENNA_Y]
    pins = [Pos(wall, y, ANTENNA_Z) * Rot(0, 90) * Cylinder(0.6, 8) for y in ANTENNA_Y]
    return Compound(children=jacks + pins)


def markings(depth, thickness):
    """Logo and labels sunk below the surface: the recess to cut, or the black inlay in it."""
    logo = Compound(children=[s for s in import_svg(carrier_case.LOGO) if s.faces()])
    logo = scale(logo, 34 / logo.bounding_box().size.X)
    center = logo.bounding_box().center()
    # Upright when the box hangs with its antennas up.
    tall = Pos(186, 46, SEAM) * Rot(0, 0, -90) * Pos(-center.X, -center.Y) * extrude(logo, 99)
    solids = [sunk(tall, Pos(0, 0, thickness - depth) * outer(), thickness)]
    for text, y in zip(ANTENNAS, ANTENNA_Y):
        label = extrude(carrier_case.lettering(text, 2.2, 0.4), thickness)
        solids.append(Pos(RIGHT - 1.5 - depth, y, 22.6) * SIDEWAYS * label)
    return Compound(children=[one for shape in solids for one in shape.solids()])


def radio_side():
    """Placeholders sized for the receivers under consideration, in their own shield cans."""
    x0, y0, x1, y1 = RADIO
    z = TOP_FACE
    cans = [(154, 4, 204, 24), (154, 28, 204, 48), (170, 53, 204, 67), (170, 71, 204, 84)]
    lids = [block(a, b, c, d, z, z + 7) for a, b, c, d in cans]
    chips = [(130, 14, 142, 26), (130, 34, 138, 42), (152, 56, 164, 76), (140, 60, 150, 76)]
    return {
        "board": ("black_board", block(x0, y0, x1, y1, z - 1.6, z)),
        "cans": ("steel", Compound(children=lids)),
        "chips": ("black_plastic", Compound(children=[block(*c, z, z + 1.6) for c in chips])),
        "plug": ("black_plastic", block(108.4, 42, 126, 66, z + 0.2, z + 7)),
    }


def contents():
    skip = ("stack-socket", "stack-socket-pins", "spacers", "heatsink", "fan")
    skip += ("ethernet",)  # the network jack moves to the underside
    found = {}
    for pieces in (parts.carrier(), {f"ssd-{n}": p for n, p in parts.ssd().items()}):
        for name, (finish, shape) in pieces.items():
            if name not in skip:
                found[f"jetson__{name}"] = (finish, Pos(SHIFT.get(name, 0), 0, DROP) * shape)
    for name, (finish, shape) in parts.wifi().items():
        found[f"jetson__wifi-{name}"] = (finish, Pos(0, 0, DROP) * shape)
    for name, piece in radio_side().items():
        found[f"radio__{name}"] = piece
    for name, piece in network_jack().items():
        found[f"jack__{name}"] = piece
    pad = block(*SPREADER, SPREADER_TOP - 0.5, SPREADER_TOP)
    found["jetson__thermal-pad"] = ("gray_plastic", pad)
    return found


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.stl"):
        old.unlink()
    shell = housing()
    inside = contents()
    hits = [n for n, (_, s) in inside.items() if carrier_case.volume(shell & s) > 0.01]
    inside["plate__check"] = ("", plate())
    names = list(inside)
    for index, first in enumerate(names):
        for second in names[index + 1 :]:
            if first.split("__")[0] == second.split("__")[0]:
                continue
            if carrier_case.volume(inside[first][1] & inside[second][1]) > 0.01:
                hits.append(f"{first} / {second}")
    print("collisions:", ", ".join(hits) or "none")
    print("housing solids:", len(shell.solids()), "valid:", shell.is_valid)
    size = shell.bounding_box().size
    hits += [n for n in ("plate__check",) if carrier_case.volume(shell & plate()) > 0.01]
    del inside["plate__check"]
    exposed = sum(face.area for face in outer().faces() if face.normal_at().Z > -0.5)
    exposed += sum(2 * channel.volume / RIB_WIDTH for channel in ribs(outer()))  # their sides
    print(f"about {exposed / 1e6:.3f} m2 of outside surface gives off heat")
    print(f"size {size.X:.0f} x {size.Y:.0f} x {size.Z:.0f} mm")

    slab = block(-300, -300, 500, 400, -5, SEAM + 0.6)
    shown = {
        "base__base": ("housing", shell & slab),
        "shell__shell": ("housing", shell - slab),
        "plate__plate": ("housing", plate()),
        "plate__screws": ("black_steel", plate_screws()),
        "shell__markings": ("inlay", markings(0.4, 0.2)),
        "shell__light": ("light", indicators()),
        "shell__button": ("housing", button()),
        "radio__antennas": ("black_steel", antenna_jacks()),
    }
    for name, (finish, shape) in (shown | inside).items():
        export_stl(shape, OUT / f"{name}__{finish}.stl", tolerance=0.05, angular_tolerance=0.2)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
