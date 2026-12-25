"""Simplified solid models of the carrier unit's contents, for fit checks and pictures.

Nothing here is a board design. The Jetson module, heatsink, fan and connectors are measured from
figure 4-2 of NVIDIA's carrier board specification, SP-11324-001 v1.0, to about 0.3 mm. Fin count,
fan blades and chip positions on the carrier are made up for the pictures.

NVIDIA's figure uses x from the left, y from the connector edge and z from the bottom of the
developer kit. `from_kit` moves its parts into case positions, which scripts/carrier_case.py
defines.
"""

import math

import layout_radio
from build123d import Align, Box, Circle, Cylinder, Polygon, Pos, RectangleRounded, Rot, extrude

# Carrier board, and the stack of boards from the case floor up.
WIDTH, DEPTH, THICKNESS = 110.0, 90.0, 1.6
FLOOR = 2.5
DECK_FACE = FLOOR + 9.0  # the radio deck faces down. Its transformers are up to 7.5 mm tall.
DECK_BACK = DECK_FACE + THICKNESS
SPACER = 11.0  # socket 8.51 mm and header 2.54 mm, Samtec SSW-110-01-T-D and TSW-110-07-T-D
BOTTOM_FACE = DECK_BACK + SPACER
TOP_FACE = BOTTOM_FACE + THICKNESS
OVERHANG = 2.0  # connectors reach past the carrier's back edge
BACK = DEPTH + OVERHANG

DECK_LEFT = (WIDTH - layout_radio.BOARD_WIDTH) / 2
KIT_BOARD_TOP = 6.4
HEATSINK_TOP = TOP_FACE + 34.77 + 1.09 - KIT_BOARD_TOP  # NVIDIA's tallest, by its tolerance
FAN_CENTER = (49.5, 60.3)
FAN_DIAMETER = 37.0

# Back edge, left to right: left side, right side and height above the carrier.
PORTS = {
    "power-jack": (9.0, 18.3, 10.9),
    "ethernet": (20.5, 37.0, 13.6),  # Bel 0826-1X1T-HS-F
    "usb-dual": (39.5, 53.7, 16.9),
    "usb-single": (56.2, 70.4, 7.5),
    "displayport": (73.0, 90.3, 6.9),
    "usb-c": (93.0, 102.0, 3.5),
}
JACK = (16.0, TOP_FACE + 23.3)  # handheld jack in the front wall: x and z
STACK = (84.3, 64.5)  # center of the 2 x 10 pins that join the two boards
KEY_PIN = (6, 1)
SUPPORTS = [(4.0, 80.0), (106.0, 80.0)]
POE = (4.0, 16.0, 29.0, 56.0)  # Silvertel Ag59600 series, 40 x 25 x 16 mm

CORNER = (Align.MIN, Align.MIN, Align.MIN)
LOW = (Align.CENTER, Align.CENTER, Align.MIN)


def block(x0, y0, x1, y1, z0, z1):
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=CORNER)


def tube(x, y, z0, z1, radius):
    return Pos(x, y, z0) * Cylinder(radius, z1 - z0, align=LOW)


def on_deck(x, y):
    """Case position of a KiCad position on the radio board. It is turned over, so x is mirrored."""
    return DECK_LEFT + layout_radio.BOARD_WIDTH - x, layout_radio.BOARD_HEIGHT - y


def deck_part(ref):
    placement = layout_radio.PLACEMENTS[ref]
    return on_deck(placement.x, placement.y)


def deck_holes():
    return [on_deck(*hole) for hole in layout_radio.MOUNTING_HOLES.values()]


def fan_position():
    return 120.7 - FAN_CENTER[0], 82.0 - FAN_CENTER[1]


def from_kit(shape):
    return Pos(120.7, 82, TOP_FACE - KIT_BOARD_TOP) * Rot(0, 0, 180) * shape


def _heatsink():
    sink = block(20.6, 40.9, 78.4, 79.5, 17, 34.6)
    sink -= tube(*FAN_CENTER, 22, 40, FAN_DIAMETER / 2)
    x = 22.2
    while x < 77:  # fins, open to both ends
        sink -= block(x, 40, x + 1.5, 80.5, 20, 32.4)
        x += 2.7
    return sink + (tube(*FAN_CENTER, 19, 32.4, 19.1) - tube(*FAN_CENTER, 22, 40, FAN_DIAMETER / 2))


def _fan():
    fan = tube(0, 0, 23, 34.2, 11.2)
    blade = Polygon(
        (10, -3.4), (14, -2.6), (17.9, 0.6), (16.6, 6.2), (13.6, 3.6), (10, 2.2), align=None
    )
    for index in range(9):
        fan += Rot(0, 0, 40 * index) * Pos(0, 0, 25) * extrude(blade, 8)
    return Pos(*FAN_CENTER) * fan


def _port(name, depth):
    """A connector shell. Its open face is flush with the outside of the case."""
    x0, x1, height = PORTS[name]
    return block(x0, BACK - depth, x1, BACK, TOP_FACE, TOP_FACE + height)


def _opening(name, depth, side, low, high):
    x0, x1, _ = PORTS[name]
    return block(x0 + side, BACK - depth, x1 - side, BACK + 1, TOP_FACE + low, TOP_FACE + high)


def _tongue(name, side, low, high):
    x0, x1, _ = PORTS[name]
    return block(x0 + side, BACK - 11, x1 - side, BACK - 1.5, TOP_FACE + low, TOP_FACE + high)


def _chips():
    """Stand-ins for the power supplies and the USB hub."""
    chips = None
    for x, y, w, d, h in (
        (40, 57, 7, 7, 1),
        (52, 58, 5, 5, 1),
        (62, 55, 6, 6, 0.9),
        (74, 55, 4, 4, 1),
        (82, 55, 5, 4, 1),
        (6, 63, 5, 5, 1),
        (13, 64, 5, 4, 1),
    ):
        chip = block(x, y, x + w, y + d, TOP_FACE, TOP_FACE + h)
        chips = chip if chips is None else chips + chip
    return chips


def _inductors():
    return block(92, 54, 99, 61, TOP_FACE, TOP_FACE + 4) + block(
        101, 54, 108, 61, TOP_FACE, TOP_FACE + 4
    )


def _hexagon(across_corners, height):
    points = [
        (
            across_corners / 2 * math.cos(a * math.pi / 3),
            across_corners / 2 * math.sin(a * math.pi / 3),
        )
        for a in range(6)
    ]
    return extrude(Polygon(*points, align=None), height)


def _pins(z0, z1, half=0.32):
    """The 2 x 10 pins. One position stays empty and is blocked in the socket, as a key."""
    x, y = STACK
    pins = []
    for column in range(10):
        for row in (-1, 1):
            if (column, row) != KEY_PIN:
                cx, cy = x + 2.54 * (column - 4.5), y + 1.27 * row
                pins.append(block(cx - half, cy - half, cx + half, cy + half, z0, z1))
    return _join(pins)


def _stack_socket():
    x, y = STACK
    body = block(x - 12.9, y - 2.5, x + 12.9, y + 2.5, BOTTOM_FACE - 8.45, BOTTOM_FACE)
    return body - _pins(0, BOTTOM_FACE - 1, 0.42)


def carrier():
    """(material, shape) for each part of the carrier with its module, in case positions."""
    top = TOP_FACE
    board = extrude(Pos(WIDTH / 2, DEPTH / 2, BOTTOM_FACE) * RectangleRounded(WIDTH, DEPTH, 1), 1.6)
    for x, y in deck_holes() + SUPPORTS:
        board -= tube(x, y, 0, 100, 1.6)
    module = {
        "module": ("green_board", block(14.7, 38.8, 84.3, 79.8, 13.8, 15)),
        "module-plate": ("steel", block(17.5, 43, 81.5, 79, 15, 17)),
        "heatsink": ("aluminum", _heatsink()),
        "fan": ("black_plastic", _fan()),
        "socket": (
            "black_plastic",
            block(12.8, 29.7, 86.2, 37.5, 6.4, 15.2)
            + block(12.8, 37.5, 15, 55.7, 6.4, 14)
            + block(84, 37.5, 86.2, 55.7, 6.4, 14),
        ),
    }
    parts = {name: (finish, from_kit(shape)) for name, (finish, shape) in module.items()}
    jack_center = (PORTS["power-jack"][0] + PORTS["power-jack"][1]) / 2
    usb = _port("usb-dual", 17.2) + _port("usb-single", 17.2)
    for name, low in (("usb-dual", 1.8), ("usb-dual", 9.8), ("usb-single", 1.2)):
        usb -= _opening(name, 12, 0.7, low, low + 5.4)
    parts |= {
        "board": ("black_board", board),
        "chips": ("black_plastic", _chips()),
        "inductors": ("gray_plastic", _inductors()),
        "poe-module": ("black_plastic", block(*POE[:2], *POE[2:], top + 1.5, top + 16)),
        "poe-label": ("white_plastic", block(7, 20, 26, 52, top + 16, top + 16.1)),
        "poe-capacitor": ("steel", tube(9, 11, top, top + 10, 4)),
        "power-jack": (
            "black_plastic",
            _port("power-jack", 14.2)
            - Pos(jack_center, BACK - 4, top + 5.8) * Rot(90) * Cylinder(3.2, 12),
        ),
        "ethernet": ("steel", _port("ethernet", 32) - _opening("ethernet", 14, 2, 2, 10.4)),
        "usb": ("steel", usb),
        "usb-tongues": (
            "blue_plastic",
            _tongue("usb-dual", 1.5, 4.8, 6.8)
            + _tongue("usb-dual", 1.5, 12.8, 14.8)
            + _tongue("usb-single", 1.5, 4.2, 6.2),
        ),
        "displayport": (
            "steel",
            _port("displayport", 13.6) - _opening("displayport", 10, 0.8, 1.2, 6.1),
        ),
        "displayport-tongue": ("black_plastic", _tongue("displayport", 2.4, 3.2, 4.2)),
        "usb-c": ("steel", _port("usb-c", 10.2) - _opening("usb-c", 7, 0.6, 0.6, 2.9)),
        "spacers": (
            "steel",
            _join([Pos(x, y, DECK_BACK) * _hexagon(6.3, SPACER) for x, y in deck_holes()]),
        ),
        "stack-socket": ("black_plastic", _stack_socket()),
        "stack-socket-pins": ("gold", _pins(TOP_FACE, TOP_FACE + 1.2)),
        "ssd-socket": ("black_plastic", block(9.5, 10, 14.6, 32, BOTTOM_FACE - 4.2, BOTTOM_FACE)),
        "wifi-socket": ("black_plastic", block(9.5, 38, 14.6, 60, BOTTOM_FACE - 4.2, BOTTOM_FACE)),
    }
    return parts


def ssd():
    z = BOTTOM_FACE - 2.6
    chips = [block(x, 14, x + 13, 28, z - 1.2, z) for x in (20, 37, 57, 74)]
    return {
        "board": ("green_board", block(13.6, 10, 93.6, 32, z, z + 0.8)),
        "chips": ("black_plastic", _join(chips)),
        "label": ("white_plastic", block(36, 11.5, 90, 30.5, z - 1.3, z - 1.2)),
    }


def wifi():
    z = BOTTOM_FACE - 2.6
    return {
        "board": ("green_board", block(13.6, 38, 43.6, 60, z, z + 0.8)),
        "can": ("steel", block(18, 40, 40, 58, z - 1.4, z)),
    }


def jack():
    """An 8-pin M8 panel jack with wires to the radio deck. Sized after Same Sky CDM809-08A-FW."""
    x, z = JACK
    outside = -3.1

    def along(start, shape):
        return Pos(x, outside - start, z) * Rot(90) * shape

    body = along(0, _hexagon(15, 2.5)) + along(2.5, Cylinder(4, 6, align=LOW))
    body += along(-2.5, Cylinder(5.4, 2.5, align=LOW)) + along(-12, Cylinder(5.4, 9.5, align=LOW))
    insert = along(1, Cylinder(3.1, 7.6, align=LOW))
    pins = []
    for index in range(8):
        angle = index * 2 * math.pi / 7
        dx, dy = (0, 0) if index == 7 else (1.9 * math.cos(angle), 1.9 * math.sin(angle))
        pins.append(along(8.6, Pos(dx, dy) * extrude(Circle(0.45), 0.1)))
    return {
        "body": ("steel", body - insert),
        "insert": ("black_plastic", insert),
        "contacts": ("gold", _join(pins)),
    }


def deck():
    """Radio deck parts that KiCad has no 3D model for. The deck faces down."""

    def box(ref, width, depth, height, start=0.0, shift=0.0):
        x, y = deck_part(ref)
        y += shift
        z = DECK_FACE - start
        return block(x - width / 2, y - depth / 2, x + width / 2, y + depth / 2, z - height, z)

    return {
        "transformers": ("black_plastic", box("T1", 12.8, 9, 7.5) + box("T2", 12.8, 9, 7.5)),
        "shield": ("steel", box("SH1", 26.7, 26.7, 5.1)),
        "adsb-board": ("green_board", box("U24", 14.8, 23.8, 0.8)),
        "adsb-can": ("steel", box("U24", 12.4, 17, 2, 0.8, 1.5)),
        "stack-header": (
            "black_plastic",
            block(
                STACK[0] - 12.7,
                STACK[1] - 2.5,
                STACK[0] + 12.7,
                STACK[1] + 2.5,
                DECK_BACK,
                DECK_BACK + 2.5,
            ),
        ),
        "stack-header-pins": ("gold", _pins(DECK_BACK + 2.5, DECK_BACK + 8.3)),
    }


def deck_board():
    width, depth = layout_radio.BOARD_WIDTH, layout_radio.BOARD_HEIGHT
    solid = block(DECK_LEFT, 0, DECK_LEFT + width, depth, DECK_FACE, DECK_BACK)
    for x, y in deck_holes():
        solid -= tube(x, y, 0, 100, 1.6)
    for ref in ("J2", "J3"):  # Samtec SMA-J-P-H-ST-EM1, from KiCad's model
        x, _ = deck_part(ref)
        z = DECK_FACE - 0.5
        solid += block(x - 3.18, -2, x + 3.18, 3.5, z - 3.18, z + 3.18)
        solid += Pos(x, -4.76, z) * Rot(90) * Cylinder(3.18, 9.52)
    return solid


def _join(shapes):
    first, *rest = shapes
    return first.fuse(*rest) if rest else first
