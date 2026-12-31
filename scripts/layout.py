"""Where everything goes on the board and on the schematic sheet.

Board positions are millimetres from the left edge and from 7 mm below the top edge, so the top
strip has negative y. Seen from the top, which
faces away from the phone:

- top edge: aircraft, Remote ID and voice SMAs plus the Remote ID jumper socket
- top left: the drone Remote ID module
- left: the aircraft amplifier and filters, the ADS-B module, then the supplies
- right: the airband receiver, with its input adapted to the north edge
- bottom left: the main controller, its antenna past the board's bottom edge
- bottom right: USB-C, which powers everything, the button and lights

The fine routing outside the airband block is in hardware/routing.json.
"""

from dataclasses import replace
from pathlib import Path

import airband_block
import power_layout
import receiver_layout
import rf_layout
import usb_layout
from geometry import GND, Artwork, Placement, Track

BOARD_WIDTH = 64
BOARD_TOP, BOARD_BOTTOM = -7, 81
# Where the point 0, 0 sits on KiCad's drawing sheet.
SHEET_ORIGIN = (100, 100)

MOUNTING_HOLES = {"H1": (3.2, 47), "H2": (60.6, 77.4), "H3": (3.2, -3.8), "H4": (60.8, -3.8)}
MOUNTING_HOLE_FOOTPRINT = "MountingHole:MountingHole_2.7mm_M2.5"
MOUNTING_HOLE_CLEARANCE = 1.5

# PCBWay regular four-layer #1, 1.6 mm nominal, 1 oz finished copper.
# (name, type, thickness, relative permittivity)
COPPER_AND_CORE = (
    ("F.Cu", "copper", 0.035, None),
    ("dielectric 1", "prepreg", 0.1855, 4.74),
    ("In1.Cu", "copper", 0.035, None),
    ("dielectric 2", "core", 1.03, 4.6),
    ("In2.Cu", "copper", 0.035, None),
    ("dielectric 3", "prepreg", 0.1855, 4.74),
    ("B.Cu", "copper", 0.035, None),
)

# --- Design rules ------------------------------------------------------------

MIN_TRACK = 0.15
MIN_CLEARANCE = 0.15
MIN_EDGE_CLEARANCE = 0.3
MIN_VIA_DIAMETER = 0.5
MIN_DRILL = 0.3
VIA_DIAMETER = 0.6
VIA_DRILL = 0.3
ZONE_CLEARANCE = airband_block.ZONE_CLEARANCE
ZONE_MIN_WIDTH = 0.2
THERMAL_GAP = 0.25
THERMAL_SPOKE = 0.3

# --- Where the blocks start --------------------------------------------------

# Alignment datum for the reusable airband block, before adapting its launch.
ANTENNA_Y = 10
AIRBAND_AT = (BOARD_WIDTH - airband_block.EDGE, ANTENNA_Y + airband_block.PLACEMENTS["J2"].x)

_airband_placements, _airband_tracks, _airband_vias = airband_block.placed_at(
    *AIRBAND_AT, quarter_turn=True
)

# No reference text on the turned block's test points and filter: it would land on other parts.
_airband_placements |= {
    ref: replace(place, label=None)
    for ref, place in _airband_placements.items()
    if ref.startswith("TP") or ref == "FL1"
}

# --- Parts -------------------------------------------------------------------


def _spot(x, y, rotation=0):
    return Placement(x, y, rotation, label=None)


PLACEMENTS = _airband_placements | {
    # Drone antenna: connector, static protection, and the socket for the cable to the module
    "J4": _spot(32, BOARD_TOP + 2.1, 90),
    "D22": _spot(27.2, -1.85, 270),
    "J5": _spot(23, -4, 180),
    # Drone Remote ID module
    "U41": Placement(20.1, 7.25, 0, label=(20.1, 21.7)),
    "C95": _spot(8.8, 2.7, 180),
    "C94": _spot(5.2, 2.4, 180),
    "C93": _spot(8.8, 4.4, 180),
    "R98": _spot(8.8, 6.1, 180),
    "R99": _spot(12.2, 23.9),
    "R100": _spot(12.2, 22.3),
    # Aircraft antenna, 978 and 1090 MHz: static protection, low-pass and high-pass filters,
    # amplifier, two-way splitter, then one filter for each band
    "J3": _spot(2.1, ANTENNA_Y, 180),
    "D21": _spot(5.63, 10.35, 270),
    "FL4": _spot(7, 9.9, 270),  # low-pass, ahead of the amplifier: phones and Bluetooth
    "C60": _spot(8.2, 15, 270),
    "L20": _spot(5.9, 16.75, 180),
    "C61": _spot(8.2, 18.5, 270),
    "U46": _spot(7.65, 21.9, 90),
    "L35": _spot(7.79, 24.55),
    "C106": _spot(9.2, 26.1, 180),
    "C107": _spot(9.2, 27.66, 180),
    "C105": _spot(4.75, 22.6, 180),
    "C100": _spot(1.73, 22.6, 180),
    "L30": _spot(2.9, 24.85, 270),
    "L31": _spot(4.975, 24.85, 270),
    "C101": _spot(2.1, 27.1, 180),
    "C102": _spot(5.75, 27.1),
    "R101": _spot(3.94, 28.6),
    "FL2": _spot(8.95, 34.4),
    "FL3": _spot(8.95, 30.25),
    "C103": _spot(12.8, 32.595),
    "C104": _spot(12.8, 30.055),
    # ADS-B module and its supply
    "U24": Placement(22.3, 34.5, 180, label=(11.4, 43.9)),
    "C63": _spot(12.9, 25.6, 180),
    "C64": _spot(12.9, 27.3, 180),
    "R41": _spot(12.9, 36.9, 180),
    "R42": _spot(12.9, 35.2, 180),
    "FB5": _spot(27.68, 48.2, 180),
    "C62": _spot(24.3, 48.2, 0),
    "R43": _spot(20.4, 48.2),
    # The aircraft amplifier's own quiet 3.3 V
    "U47": _spot(6.5, 39),
    "C108": _spot(3.2, 39, 90),
    "C109": _spot(9.6, 38.05, 270),
    # 3.3 V for the digital parts
    "U43": _spot(10, 50.6),
    "L33": _spot(5.7, 52.3, 180),
    "C120": _spot(13.9, 51.55),
    "C121": _spot(2.2, 53, 270),
    "R115": _spot(8.1, 47.5),
    "R116": _spot(11.2, 47.5),
    # Main controller. The board ends where its antenna begins.
    "U40": Placement(10, 74.25, 180, label=None),
    "C92": _spot(21.8, 78.3),
    "C91": _spot(22, 73.2),
    "C90": _spot(21.8, 76.7),
    "R90": _spot(21.8, 75.1),
    "SW1": _spot(4.6, 57.6),
    "R39": _spot(12, 57.2),
    "R40": _spot(12, 55.6),
    "TP20": _spot(12, 59),
    "TP21": _spot(14.4, 59),
    "TP22": _spot(16.8, 59),
    "TP23": _spot(13.8, 53.7),
    "TP24": _spot(16.8, 49.6),
    "TP26": _spot(16.8, 51.7),
    # Button and lights, in one row
    "SW2": _spot(25, 67.5),
    "R93": _spot(22.6, 59.9),
    **{f"D{31 + i}": _spot(33 + 5 * i, 67.5) for i in range(4)},
    **{f"R{94 + i}": _spot(33 + 5 * i, 69.3, 180) for i in range(4)},
    # USB-C
    "J1": _spot(60.6, 65.6, 90),
    "U20": _spot(52.5, 65.4, 0),
    "R33": _spot(52.4, 68.9, 180),
    "R34": _spot(52.4, 70.4, 180),
    "R31": _spot(56.2, 71.9),
    "R91": _spot(56.2, 73.5),
    "R32": _spot(54.1, 75.2),
    "R92": _spot(54.1, 76.8),
}

# --- Copper ------------------------------------------------------------------


def _rf(net, *points, width=airband_block.RF_TRACK):
    return Track(net, points, width)


RF_TRACKS = (
    _rf("ANT3", (32, -4.9), (32, -2.6), (31.4, -2), (26.4, -2), (24.4, -4), (24.05, -4)),
    _rf("ANT2", (2.1, 10), (7.6, 10), (8.2, 10.6), (8.2, 14.225)),
    _rf("HPF_MID", (8.2, 15.775), (8.2, 17.725)),
    _rf("HPF_MID", (8.2, 16.75), (6.69, 16.75)),
    _rf("AMP_IN", (8.2, 19.275), (8.2, 21.025)),
    _rf("AMP_OUT", (7, 22.775), (6.825, 22.6), (5.525, 22.6)),
    _rf("AMP_OUT", (7, 22.775), (7, 24.55)),
    _rf("SPLIT_IN", (3.975, 22.6), (2.555, 22.6)),
    _rf("SPLIT_IN", (3.94, 22.6), (3.94, 23.1), (2.98, 24.06), (2.9, 24.06)),
    _rf("SPLIT_IN", (3.94, 23.1), (4.9, 24.06), (4.975, 24.06)),
    _rf("SPLIT_A", (2.9, 25.64), (2.9, 31.8), (5.5, 34.4), (7.55, 34.4)),
    _rf("SPLIT_B", (4.975, 25.64), (4.975, 29.55), (5.675, 30.25), (7.5, 30.25)),
    # Wider, because FL2's own pad keeps the ground away on one side.
    _rf(
        "SAW_A",
        *((10.35, 34.4), (11.2, 34.4), (11.45, 34.15), (11.45, 33.17), (12.025, 32.595)),
        width=0.27,
    ),
    _rf("SAW_B", (10.4, 30.25), (11.83, 30.25), (12.025, 30.055)),
    _rf("ADSB_RF", (13.575, 32.595), (16.05, 32.595)),
    _rf("UAT_RF", (13.575, 30.055), (16.05, 30.055)),
)

# Ground vias inside the large pads under the modules and the charger.
PAD_VIAS = (
    *((GND, 23.94 + x, 39.66 + y) for x in (-0.6, 0.6) for y in (-0.6, 0.6)),
    *((GND, 22.44 + x, 30.45 + y) for x in (-1.6, 0, 1.6) for y in (-1.6, 0, 1.6)),
    *((GND, 20.93 + x, 10.078 + y) for x in (-1.6, 0, 1.6) for y in (-1.6, 0, 1.6)),
    *((GND, 11.5 + x, 71.79 + y) for x in (-1.3, 0, 1.3) for y in (-1.3, 0, 1.3)),
    # Between the two rows of pads under each aircraft filter, and beside the amplifier
    *((GND, 9.15, 34.4 + y) for y in (-0.9, 0, 0.9)),
    *((GND, 8.95, 30.25 + y) for y in (-0.3, 0.8)),
    *((GND, x, y) for x, y in ((5.8, 21.025), (9.4, 22.5))),
    # Along the top edge and beside the drone antenna's track
    *((GND, x, -6) for x in (8, 13, 18, 27, 38, 44, 50, 56)),
    *((GND, x, -2.5) for x in (8, 13, 18)),
    *((GND, x, y) for x, y in ((26.9, -3.2), (25.4, -1.3), (33.2, -1.3), (30.9, -0.9))),
    # Beside the ground pads of the left and top antenna connectors
    *((GND, x, y) for x in (1, 2.4, 3.8) for y in (5.95, 8.6, 11.4, 14.05)),
    *((GND, x, y) for x in (27.95, 30.6, 33.4, 36.05) for y in (-6, -4.8, -3.6)),
    # Beside the drone module's ground pads at its top end
    *((GND, x, 1.5) for x in (24.1, 21.56)),
)

CONVERTER_TRACKS = (
    Track(GND, ((5.8, 21.025), (7, 21.025)), 0.4),
    Track(GND, ((8.3, 22.775), (9.125, 22.775), (9.4, 22.5)), 0.4),
    Track(GND, ((49.3, 59.37), (49.3, 60.7)), 0.3),
    Track("3V3_AMP", ((8.5775, 24.55), (9.975, 24.55), (9.975, 27.66)), 0.4),
)
CONVERTER_VIAS = (
    *(("+3V3", x, 50.9) for x in (3.6, 4.3, 5)),
    *(("+3V3", 22.2, y) for y in (47.4, 48.1, 48.8)),
    *(("+3V3", 24.6, y) for y in (60, 60.7)),
    (GND, 49.3, 60.7),
    # USB-C's 5 V, from the outer layers to the inner one
    *(("+5V", x, y) for x in (34, 36, 38) for y in (56, 57)),
)

ROUTING_FILE = Path(__file__).resolve().parents[1] / "hardware/routing.json"
_routed_tracks, _routed_vias = airband_block.read_routing(ROUTING_FILE)

TRACKS = _airband_tracks + RF_TRACKS + CONVERTER_TRACKS + _routed_tracks
# Stitch the two ground strips behind U40, clear of both CC sense traces and its antenna.
U40_RETURN_VIAS = tuple((GND, x, y) for x in (5.5, 7.5, 9.5, 11.5, 13.5) for y in (75.8, 79.8))
VIAS = _airband_vias + PAD_VIAS + CONVERTER_VIAS + _routed_vias + U40_RETURN_VIAS

PLACEMENTS, TRACKS, VIAS = power_layout.apply(PLACEMENTS, TRACKS, VIAS)
PLACEMENTS, TRACKS, VIAS = rf_layout.apply(PLACEMENTS, TRACKS, VIAS)
PLACEMENTS, TRACKS, VIAS = receiver_layout.apply(PLACEMENTS, TRACKS, VIAS)
PLACEMENTS, TRACKS, VIAS = usb_layout.apply(PLACEMENTS, TRACKS, VIAS)

# Clear of through holes, the shield lands and the revised return paths.
for _ref, _label in {
    "U3": (57.4, 38.84),
    "U4": (43.1, 7.34),
    "U5": (37.3, 25.04),
    "U6": (50.8, 18.44),
    "U7": (47.6, 53.34),
    "U8": (37.7, 42.04),
    "SH1": (33.3, 17.24),
    "Y1": (38.8, 48.04),
}.items():
    PLACEMENTS[_ref] = replace(PLACEMENTS[_ref], label=_label)

_RIGHT, _TOP, _BOTTOM = BOARD_WIDTH - 0.5, BOARD_TOP + 0.5, BOARD_BOTTOM - 0.5
_AREA = ((0.5, _TOP), (_RIGHT, _TOP), (_RIGHT, _BOTTOM), (0.5, _BOTTOM))
GROUND_AREAS = tuple((layer, _AREA) for layer in ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"))
# Supplies that carry real current get areas. In1 stays ground everywhere, and In2 stays ground
# under the airband receiver and the aircraft antenna's splitter.
POWER_AREAS = (
    (
        *("In2.Cu", "+3V3"),
        (
            *((6.6, 1), (29.6, 1), (29.6, 49.6), (17.2, 49.6), (17.2, 24.6)),
            *((9.6, 24.6), (9.6, 7.4), (6.6, 7.4)),
        ),
    ),
    # Leave an In2 ground margin at U40. Stay south of LED1 and west of CC1_SENSE.
    (
        "In2.Cu",
        "+3V3",
        (
            (1, 50),
            (8.4, 50),
            (8.4, 59.6),
            (29, 59.6),
            (29, 79.35),
            (14.4, 79.35),
            (14.4, 74.65),
            (1.65, 74.65),
            (1.65, 61),
            (1, 61),
        ),
    ),
    ("B.Cu", "+3V3", ((21.7, 46.9), (25.6, 46.9), (25.6, 61.6), (21.7, 61.6))),
    (
        *("In2.Cu", "+5V"),
        (
            *((3.2, 37.2), (15, 37.2), (15, 53), (41.6, 53)),
            *((41.6, 58.8), (9.4, 58.8), (9.4, 43.4), (3.2, 43.4)),
        ),
    ),
    (
        *("B.Cu", "+5V"),
        (
            *((31, 53.9), (41.4, 53.9), (41.4, 60), (57.6, 60)),
            *((57.6, 70.6), (55, 70.6), (55, 63), (31, 63)),
        ),
    ),
    (
        "F.Cu",
        "+3V3",
        ((1.2, 50.5), (5.4, 50.5), (5.4, 53.4), (3.4, 53.4), (3.4, 52.7), (1.2, 52.7)),
    ),
)
# Parts whose ground pads join the ground areas directly, without thermal gaps.
SOLID_GROUND_PARTS = (
    *airband_block.SOLID_GROUND_PARTS,
    "J1",
    "J3",
    "J4",
    "J5",
    "TP26",
    "U20",
    "U24",
    "U46",
    "FL2",
    "FL3",
    "C36",
)

# --- Silkscreen --------------------------------------------------------------

# The clockwise mark shares its left edge with the 2.7 mm bore in H4.
_LOGO_LENGTH = 12.5
_LOGO_WIDTH = _LOGO_LENGTH * 967 / 5623.7  # viewBox height / width
_LOGO_X = MOUNTING_HOLES["H4"][0] - 1.35 + _LOGO_WIDTH / 2
ARTWORK = (Artwork("skywatch-logo.svg", _LOGO_X, 7.15, _LOGO_LENGTH, rotation=90),)
# Matte black. KiCad's own "Black" is see-through and looks brown over copper.
SOLDER_MASK_COLOR = "#060607F8"
SILKSCREEN_COLOR = "White"
REFERENCE_TEXT_SIZE = 0.8
REFERENCE_TEXT_THICKNESS = 0.13

# --- Schematic sheet ---------------------------------------------------------

TITLE = "Skywatch Receiver"
DATE = "2026-12-28"
PAPER = "A1"
# In the title blocks of the schematic and the board, from the bottom line up.
LICENSE_NOTES = (
    "Source: https://github.com/vselvarajijay/skywatch-node",
    "WITHOUT ANY EXPRESS OR IMPLIED WARRANTY. See hardware/NOTICE.txt",
    "Licensed under CERN-OHL-P v2 (https://cern.ch/cern-ohl)",
    "Copyright 2026 the skywatch-node contributors",
)

# Small parts, down each column, in signal order.
_CHAIN = """
D4 L1 C5 L2 C6 L3 C7 C8 L4 FB1 C9 C10 C11 L5 \
C12 L6 C13 L7 C14 L8 C15 L9 C16 C17 L10
FB2 C18 C19 R24 R23 R22 R28 L14 C37 C38 L15 C20 L11 C21 \
R6 C22 R7 C23 R8 R9 R10 L12 C24 R13 L13
C25 C26 R14 R15 R16 R17 R18 R25 C35 R26 R27 C36 R29 R30 \
FB3 C27 C28 C29 C30 R19 R20 R21 C31 FB4 C32
C33 C34 D21 C60 L20 C61 L35 C106 C107 C105 C100 L30 L31 R101 C101 C102 C103 C104 \
FB5 C62 C63 C64 R41 R42 R43 R98 C93 C94 C95
R99 R100 R31 R32 R91 R92 R33 R34 R90 C90 C91 C92 R39 R40 \
R93 R94 D31 R95 D32 R96 D33 R97 D34
C120 L33 C121 R115 R116 C108 C109 D22
"""
_COLUMNS = [line.split() for line in _CHAIN.strip().splitlines()]

SYMBOL_POSITIONS = {
    ref: (380 + 58 * column, 45 + 20 * row)
    for column, refs in enumerate(_COLUMNS)
    for row, ref in enumerate(refs)
} | {
    "J1": (55, 70),
    "U20": (55, 125),
    "U43": (55, 180),
    "U47": (55, 230),
    "U46": (55, 280),
    "FL2": (55, 325),
    "FL3": (55, 370),
    "SW1": (55, 405),
    "SW2": (55, 430),
    "J3": (55, 485),
    "J4": (55, 525),
    "J5": (95, 485),
    "FL4": (95, 525),
    "U40": (160, 90),
    "U41": (160, 185),
    "U24": (160, 275),
    "J2": (270, 50),
    "D5": (270, 85),
    "U4": (270, 120),
    "U5": (270, 155),
    "U9": (270, 190),
    "U10": (270, 225),
    "FL1": (270, 260),
    "U6": (270, 295),
    "U7": (270, 335),
    "U8": (270, 385),
    "Y1": (270, 425),
    "U3": (270, 460),
    "SH1": (270, 495),
    **{f"TP{i}": (110 + 14 * i, 520 + 15 * (i % 2)) for i in range(1, 7)},
    **{f"TP{i}": (14 * i - 60, 520 + 15 * (i % 2)) for i in (20, 21, 22, 23, 24, 26)},
}
SYMBOL_ROTATIONS = {
    ref: 90
    for refs in _COLUMNS
    for ref in refs
    if ref not in ("D4", "D21", "D22") and ref[:2] != "D3"
}
POWER_FLAGS = {
    f"#FLG{index:02}": (net, (40 + 14 * index, 565))
    for index, net in enumerate(
        ("GND", "+3V3", "+5V", "5V_R", "3V3_LNA", "3V3_MIX", "3V3_CLK", "SW_VDD", "3V3_A"),
        start=1,
    )
}
SHEET_NOTES = (
    ("USB-C, SUPPLIES, AIRCRAFT AMPLIFIER AND FILTERS", 30, 30),
    ("MAIN CONTROLLER, DRONE REMOTE ID, ADS-B MODULE", 120, 30),
    ("AIRBAND RECEIVER 118 to 137 MHz, receive only", 235, 30),
    (
        "Small parts in signal order, down each column: airband, ADS-B, controllers, supplies",
        372,
        30,
    ),
    ("The aviation receivers have no transmitter. The two ESP32 modules contain radios.", 30, 585),
)
