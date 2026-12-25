"""Exterior concept for the pocket receiver: a magnetic battery pack with two radios in it.

    BOARD=radio python3 scripts/pocket_concept.py

Writes build/pocket/parts/ for scripts/pocket_render.py and checks that everything fits.
Its circuit board is still a placeholder block: the real one, hardware/pocket/, does not fit
yet. The cell, the coil and the phone are blocks too.

Axes, seen from behind the phone: x to the right from the middle, y up from the phone's bottom
edge, z away from the phone's back, in mm.
"""

import math
import sys
from pathlib import Path

import carrier_case
from build123d import (
    Compound,
    Cylinder,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    export_stl,
    import_svg,
    loft,
    scale,
)
from carrier_parts import LOW, block
from flat_concept import connector, extrude, sunk

OUT = Path(__file__).resolve().parents[1] / "build/pocket/parts"

WIDTH, BOTTOM, TOP = 71.0, 4.0, 102.0
CREST = 19.4
FALL = 3.0  # degrees, on both sides of the diagonal crease
SEAM = 5.0
RING = (0.0, 58.0)  # assumed: Apple's drawing gives the real center of the phone's magnets
PHONE = (71.9, 150.0, 8.75)  # Apple's published size
PLATEAU = (106.0, 2.6, 1.9)  # assumed lower edge; heights as reported by a user, not by Apple

COIL_Z = (0.8, 3.8)
CELL = (-31.0, 12.0, 4.1, 31.0, 92.0, 10.4)
BOARD = (-32.0, 7.0, 32.0, 97.0)
BOARD_Z = (10.9, 11.9)
# Screw-on antennas with a swivel elbow, one on each side, so that both stay beside the phone and
# out of the pictures it takes. Side, length above the elbow, radius.
ANTENNAS = {"aircraft": (-1, 58.0, 4.0), "voice": (1, 150.0, 4.4)}
ELBOW = (44.0, 84.0)  # x (mirrored for the left side), y
AXIS = 11.4
ROW_Y = 22.0
BUTTON_X = -11.0
DOTS = (-1.0, 4.0, 9.0, 14.0)
# Cameras: assumed positions, and the view of a 13 mm equivalent lens, the widest on the phone.
LENSES = [(-23.0, 137.0), (-23.0, 118.0), (-6.0, 127.5)]
VIEW = (45.0, 53.1)  # degrees from straight ahead, across and along the phone
PUPIL = 3.0  # assumed depth behind the glass where the view starts

PORT = (
    30.0,
    12.5,
)  # y and z of the USB-C port, on the right side so that a table does not block it

# The kickstand: a frame that lies flush in the back and swings out around its top bar.
HINGE = (62.0, 15.0)  # y, z
LEG = 53.0
OPEN = 60.0  # degrees


def outline(d=0.0):
    x, y0, y1 = WIDTH / 2 - d, BOTTOM + d, TOP - d
    big, small = 10 - 0.586 * d, 7 - 0.586 * d
    points = [(-x + big, y0), (x - small, y0), (x, y0 + small), (x, y1 - big)]
    points += [(x - big, y1), (-x + small, y1), (-x, y1 - small), (-x, y0 + big)]
    return Polygon(*points, align=None)


def outer(d=0.0):
    """The housing, or with `d` its room inside."""
    body = extrude(outline(d), CREST - d)
    fold = Pos(0, 53, CREST - d) * Rot(0, 0, 62)
    for side in (1, -1):
        low, high = (0, 200) if side > 0 else (-200, 0)
        body -= fold * Rot(-FALL * side) * block(-200, low, 200, high, 0, 60)
    # Sloped edges, so that it feels thinner in the hand than it is.
    # The top one starts lower, to stay out of the cameras' view.
    half = WIDTH / 2
    for turn, reach, z in ((0, half, 16), (180, half, 16), (90, 49, 10.5), (270, 49, 14.5)):
        edge = Pos(0, 53, 0) * Rot(0, 0, turn) * Pos(reach - d, 0, z - 0.52 * d)
        body -= edge * Rot(0, 35) * block(-300, -300, 300, 300, 0, 90)
    return body


def grooves(body):
    """Shallow lines along the crease, on the upper left half."""
    cuts = []
    for index in range(5):
        lane = Pos(0, 53) * Rot(0, 0, 62) * block(-200, 4 + 5 * index, 200, 6 + 5 * index, 0, 60)
        cuts.append(sunk(lane & block(-27, 69, 27, 91, 0, 60), body, 0.7))
    return Compound(children=[s for cut in cuts for s in cut.solids()])


def on_face(x, y):
    """The height of the outside surface at one point."""
    probe = outer() & Pos(x, y, 0) * Cylinder(0.05, 60, align=LOW)
    return probe.bounding_box().max.Z


def markings(depth, thickness):
    logo = Compound(children=[s for s in import_svg(carrier_case.LOGO) if s.faces()])
    logo = scale(logo, 24 / logo.bounding_box().size.X)
    center = logo.bounding_box().center()
    tall = Pos(0, 42) * Pos(-center.X, -center.Y) * extrude(logo, 60)
    return sunk(tall, Pos(0, 0, thickness - depth) * outer(), thickness)


def frame(grow=0.0):
    """The kickstand from above."""
    x, y0, y1, cut = 28 + grow, HINGE[0] - LEG - grow, HINGE[0] + 2.5 + grow, 7.0
    points = [(-x + cut, y0), (x - cut, y0), (x, y0 + cut), (x, y1), (-x, y1), (-x, y0 + cut)]
    inside = block(-22 + grow, HINGE[0] - LEG + 6 + grow, 22 - grow, HINGE[0] - 2.5 - grow, 0, 60)
    return extrude(Polygon(*points, align=None), 60) - inside


def stand():
    return sunk(frame(), outer(), 2.4)


def housing():
    body = outer()
    room = outer(1.6) & block(-99, -99, 99, 199, 0.8, 99)
    room -= sunk(frame(1.0), outer(), 3.7)
    body -= room
    body -= grooves(outer()) + sunk(frame(0.25), outer(), 2.7)
    body -= block(18, HINGE[0] - LEG - 6, 26, HINGE[0] - LEG + 1, 15.5, 60)  # to lift the leg
    body -= markings(0.3, 0.5)
    for side, _, _ in ANTENNAS.values():
        body -= sideways(side, WIDTH / 2 - 4.4) * Cylinder(4.9, 2.4, align=LOW)  # its nut
        body -= sideways(side, WIDTH / 2 - 4) * Cylinder(3.4, 9, align=LOW)
        body -= sideways(side, WIDTH / 2 - 1.2) * Cylinder(5.6, 9, align=LOW)
    body -= port(0.3)
    for x in DOTS:
        body -= Pos(x, ROW_Y, 5) * Cylinder(0.8, 30, align=LOW)
    body -= Pos(BUTTON_X, ROW_Y, 5) * Cylinder(3.5, 30, align=LOW)
    line = block(-99, -99, 99, 199, SEAM, SEAM + 0.8)
    return body - (line - extrude(outline(0.7), 40))


def port(gap=0.0):
    """USB-C opening in the right side."""
    y, z = PORT
    half = 4.5 + gap
    slot = block(26, y - half + 1.6, 40, y + half - 1.6, z - 1.6 - gap, z + 1.6 + gap)
    for side in (-1, 1):
        rod = Pos(26, y + side * (half - 1.6), z) * Rot(0, 90)
        slot += rod * Cylinder(1.6 + gap, 14, align=LOW)
    return slot


def sideways(side, x):
    """A place on an antenna connector's axis, pointing out of that side."""
    return Pos(side * x, ELBOW[1], AXIS) * Rot(0, 90 * side)


def antennas():
    """Pointing straight up. Each one turns on its connector and bends outward at the elbow."""
    found = {}
    for name, (side, length, radius) in ANTENNAS.items():
        arm = sideways(side, WIDTH / 2 - 1.1) * Cylinder(4, ELBOW[0] - WIDTH / 2 + 1.1, align=LOW)
        up = Pos(side * ELBOW[0], ELBOW[1], AXIS) * Rot(-90)
        whip = Pos(0, 0, -5) * Cylinder(radius, 16, align=LOW)
        whip += Pos(0, 0, 11) * Cylinder(radius * 0.7, length - 11, align=LOW)
        found[name] = ("black_plastic", arm + up * whip)
        found[f"{name}-jack"] = ("gold", sideways(side, WIDTH / 2 - 4.2) * connector(6))
    return found


def camera_views():
    """What each camera sees in the first 200 mm, as if every one were the widest."""
    glass = PLATEAU[1] + PLATEAU[2]
    views = []
    for x, y in LENSES:
        ends = []
        for z in (0.0, 200.0):
            wide, tall = (2 * (PUPIL + z) * math.tan(math.radians(a)) for a in VIEW)
            ends.append(Pos(x, y, glass + z) * Rectangle(wide, tall))
        views.append(loft(ends))
    return views


def contents():
    x0, y0, x1, y1 = BOARD
    z = BOARD_Z[1]
    board = block(x0, y0, x1, y1, *BOARD_Z) & extrude(outline(2.2), 40)
    for side in (-1, 1):  # the jacks sit in slots at the edge
        slot = block(30.8, ELBOW[1] - 5.4, 40, ELBOW[1] + 5.4, 0, 99)
        board -= slot if side > 0 else Rot(0, 0, 180) * Pos(0, -2 * ELBOW[1]) * slot
    y = PORT[0]
    board -= block(25.5, y - 5, 40, y + 5, 0, 99)
    socket = (port() & block(26, 0, 34, 99, 0, 99)) - (port(-0.35) & block(27, 0, 40, 99, 0, 99))
    ring = Cylinder(27, 1.6, align=LOW) - Cylinder(23, 2, align=LOW)
    coil = Cylinder(21.5, 2.4, align=LOW) - Cylinder(10, 3, align=LOW)
    middle = Pos(*RING, COIL_Z[0])
    cans = [(0, 66, 24, 90), (-24, 66, -4, 90)]  # voice band receiver, and the aircraft receiver
    # Bluetooth to the phone, drone receiver, voice channel splitter, power
    chips = [(-20, 34, -4.6, 54.5), (1, 32, 19, 57.5), (-19, 18, -5, 32), (2, 18, 12, 28)]
    return {
        "coil__magnets": ("dark_steel", middle * ring),
        "coil__winding": ("gold", middle * coil),
        "cell__cell": ("gray_plastic", block(*CELL[:2], *CELL[3:5], CELL[2], CELL[5])),
        "board__board": ("black_board", board),
        "board__port": ("steel", socket),
        "board__cans": (
            "steel",
            Compound(children=[block(a, b, c, d, z, z + 3.2) for a, b, c, d in cans]),
        ),
        "board__chips": (
            "black_plastic",
            Compound(children=[block(a, b, c, d, z, z + 2.4) for a, b, c, d in chips]),
        ),
    }


def phone():
    """A plain block with the published outside size, for scale only."""
    w, h, t = PHONE
    edge, rise, lens = PLATEAU
    slab = Pos(0, h / 2, 0) * RectangleRounded(w, h, 11)
    raised = Pos(0, (edge + h - 1.5) / 2, 0) * RectangleRounded(w - 3, h - 1.5 - edge, 10)
    body = Pos(0, 0, -t) * extrude(slab, t) + extrude(raised, rise)
    inner = Pos(0, h / 2, 0) * RectangleRounded(w - 3, h - 3, 9.5)
    glass = [Pos(x, y, rise) * Cylinder(7.5, lens, align=LOW) for x, y in LENSES]
    return {
        "phone__body": ("aluminum", body),
        "phone__screen": ("black_plastic", Pos(0, 0, -t - 0.1) * extrude(inner, 0.1)),
        "phone__lenses": ("black_plastic", Compound(children=glass)),
    }


def standing():
    """How far the phone leans when its bottom edge and the open leg both touch the table."""
    y = HINGE[0] - LEG * math.cos(math.radians(OPEN))
    z = HINGE[1] + LEG * math.sin(math.radians(OPEN))
    lean = math.atan2(y, z)
    return math.degrees(lean), y * math.sin(lean) + z * math.cos(lean)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.stl"):
        old.unlink()
    shell, inside, rods, handset = housing(), contents(), antennas(), phone()
    everything = {"shell__shell": ("housing", shell)} | inside | handset
    everything["stand__stand"] = ("housing", stand())
    everything |= {f"antenna__{name}": piece for name, piece in rods.items()}
    names, hits = list(everything), []
    for index, first in enumerate(names):
        for second in names[index + 1 :]:
            if first.split("__")[0] == second.split("__")[0]:
                continue
            overlap = carrier_case.volume(everything[first][1] & everything[second][1])
            if overlap > 0.01:
                hits.append(f"{first} / {second} {overlap:.1f}")
    seen = {"case": shell, "stand": stand()} | {name: shape for name, (_, shape) in rods.items()}
    for name, shape in seen.items():
        if any(carrier_case.volume(shape & view) > 0.01 for view in camera_views()):
            hits.append(f"{name} in a camera's view")
    print("collisions:", ", ".join(hits) or "none")
    print("housing solids:", len(shell.solids()), "valid:", shell.is_valid)
    size = shell.bounding_box().size
    print(f"size {size.X:.0f} x {size.Y:.0f} x {size.Z:.1f} mm without antennas")
    cell = [CELL[i + 3] - CELL[i] for i in range(3)]
    print(f"cell space {cell[0]:.0f} x {cell[1]:.0f} x {cell[2]:.1f} mm")
    lean, foot = standing()
    print(f"on its stand it leans back {lean:.0f} degrees, with the foot {foot:.0f} mm behind")
    slab = block(-99, -99, 99, 199, -5, SEAM + 0.4)
    everything["shell__shell"] = ("housing", shell - slab)
    everything["base__base"] = ("housing", shell & slab)
    everything["shell__markings"] = ("inlay", markings(0.3, 0.2))
    dots = [Pos(x, ROW_Y, on_face(x, ROW_Y) - 1.5) * Cylinder(0.75, 1.4, align=LOW) for x in DOTS]
    everything["shell__light"] = ("light", Compound(children=dots))
    cap = Pos(BUTTON_X, ROW_Y, on_face(BUTTON_X, ROW_Y) - 1.6) * Cylinder(3.2, 1.2, align=LOW)
    everything["shell__button"] = ("housing", cap)
    for name, (finish, shape) in everything.items():
        export_stl(shape, OUT / f"{name}__{finish}.stl", tolerance=0.04, angular_tolerance=0.15)
    return 1 if hits or len(shell.solids()) != 1 else 0


if __name__ == "__main__":
    sys.exit(main())
