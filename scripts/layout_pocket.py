"""Where everything goes on the pocket receiver's board.

Same units and names as layout.py. Seen from the top, which faces away from the phone:

- top left: the drone Remote ID module, its antenna past the board's top edge
- left: the aircraft antenna, its splitter and the ADS-B module, then the two power converters
- right: the airband receiver, the block from airband_block.py turned so its antenna faces right
- bottom left: the main controller, its antenna past the board's bottom edge
- bottom right: USB-C, the battery charger, the button and lights, the battery and phone plugs

The fine routing outside the airband block is in hardware/pocket/routing.json.
"""

from dataclasses import replace
from pathlib import Path

import airband_block
from layout import *  # noqa: F403  everything not named below is the same as on Rev B
from layout import GND, Artwork, Placement, Track
from layout_rev_c import COPPER_AND_CORE  # noqa: F401

BOARD_WIDTH = 64
BOARD_HEIGHT = 81
MOUNTING_HOLES = {"H1": (3.2, 47), "H2": (60.6, 77.4)}
SLOTS = ()
ZONE_CLEARANCE = airband_block.ZONE_CLEARANCE

# Both antenna connectors sit this far below the top edge, one on each side.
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
    # Drone Remote ID module. The board ends where its antenna begins.
    "U41": Placement(20.1, 7.25, 0, label=(20.1, 4)),
    "C95": _spot(8.8, 2.7, 180),
    "C94": _spot(5.2, 2.4, 180),
    "C93": _spot(8.8, 4.4, 180),
    "R98": _spot(8.8, 6.1, 180),
    "R99": _spot(12.2, 22.3),
    "R100": _spot(12.2, 23.9),
    # Aircraft antenna, 978 and 1090 MHz: static protection, high-pass filter, two-way splitter
    "J3": _spot(2.1, ANTENNA_Y, 180),
    "D21": _spot(5.63, 10.35, 270),
    "C60": _spot(8.2, 15, 270),
    "L20": _spot(5.9, 16.75, 180),
    "C61": _spot(8.2, 18.5, 270),
    "C100": _spot(1.9, 29.3, 180),
    "L30": _spot(6.4, 32.595),
    "L31": _spot(6.4, 30.055),
    "R101": _spot(8.9, 31.325, 90),
    "C101": _spot(10.5, 33.7, 270),
    "C102": _spot(10.5, 28.95, 90),
    "C103": _spot(12.8, 32.595),
    "C104": _spot(12.8, 30.055),
    # ADS-B module and its supply
    "U24": Placement(22.3, 34.5, 180, label=(22.3, 35)),
    "C63": _spot(12.9, 25.6, 180),
    "C64": _spot(12.9, 27.3, 180),
    "R41": _spot(8.6, 25.4, 180),
    "R42": _spot(12.9, 35.3, 180),
    "FB5": _spot(27.68, 48.2, 180),
    "C62": _spot(24.3, 48.2, 0),
    "R43": _spot(20.4, 48.2),
    # 5 V for the airband receiver and the phone charging module
    "U45": Placement(11.7, 41, 0, label=None),
    "L34": _spot(6.49, 41),
    "C125": _spot(11.9, 38.2, 180),
    "C113": _spot(11.54, 43.4),
    "C114": _spot(11.54, 45.4),
    "C126": _spot(8.0, 45.4, 180),
    "R119": _spot(14.0, 44.9, 90),
    "R120": _spot(14.0, 41.6, 90),
    "R114": _spot(8.4, 37.4),
    # 3.3 V for the digital parts
    "U43": _spot(10, 50.6),
    "L33": _spot(5.7, 52.3, 180),
    "C120": _spot(13.9, 51.55),
    "C121": _spot(2.2, 53, 270),
    "R115": _spot(8.1, 47.5),
    "R116": _spot(11.2, 47.5),
    # Main controller. The board ends where its antenna begins.
    "U40": Placement(10, 74.25, 180, label=(10, 77)),
    "C92": _spot(21.8, 78.3),
    "C91": _spot(22, 73.2),
    "C90": _spot(21.8, 76.7),
    "R90": _spot(21.8, 75.1),
    "SW1": _spot(4.6, 57.6),
    "R39": _spot(12, 57.2),
    "R40": _spot(12, 55.6),
    "R113": _spot(16.2, 57),
    "TP20": _spot(12, 59),
    "TP21": _spot(14.4, 59),
    "TP22": _spot(16.8, 59),
    "TP23": _spot(13.8, 53.7),
    "TP24": _spot(16.8, 49.6),
    "TP25": _spot(16.8, 53.8),
    "TP26": _spot(16.8, 51.7),
    # Button and lights, in one row
    "SW2": _spot(25, 67.5),
    "D30": _spot(22.6, 62.6),
    "R93": _spot(22.6, 59.9),
    **{f"D{31 + i}": _spot(33 + 5 * i, 67.5) for i in range(4)},
    **{f"R{94 + i}": _spot(33 + 5 * i, 69.3, 180) for i in range(4)},
    # Switched 5 V for the phone charging module
    "U44": _spot(30.4, 62.4),
    "C122": _spot(34.1, 60.6),
    "C123": _spot(26.6, 61.2, 180),
    "C124": _spot(26.6, 63, 180),
    "R117": _spot(34.1, 63.4),
    "R118": _spot(29.6, 59.4),
    "J8": _spot(30.4, 76),
    # USB-C
    "J1": _spot(60.6, 65.6, 90),
    "U20": _spot(52.5, 65.4, 0),
    "R33": _spot(52.4, 68.9, 180),
    "R34": _spot(52.4, 70.4, 180),
    "R31": _spot(56.2, 71.9),
    "R91": _spot(56.2, 73.5),
    "R32": _spot(54.1, 75.2),
    "R92": _spot(54.1, 76.8),
    # Battery and its charger
    "J7": _spot(44.9, 76),
    "U42": Placement(43.5, 57, 180, label=None),
    "C110": _spot(47.2, 58.1, 270),
    "C111": _spot(48.7, 61.4),
    "C112": _spot(48.7, 63.4),
    "C115": _spot(45.05, 61.5, 180),
    "C116": _spot(45.2, 64.2),
    "L32": _spot(40.2, 63.4, 180),
    "C117": _spot(38.2, 57.6, 180),
    "C118": _spot(34.6, 57.6, 180),
    "C119": _spot(38.2, 55.5, 180),
    "R110": _spot(43.4, 53),
    "R111": _spot(39.6, 53.2, 180),
    "R112": _spot(39.6, 51.6, 180),
}

# --- Copper ------------------------------------------------------------------


def _rf(net, *points):
    return Track(net, points, airband_block.RF_TRACK)


RF_TRACKS = (
    _rf("ANT2", (2.1, 10), (7.6, 10), (8.2, 10.6), (8.2, 14.225)),
    _rf("HPF_MID", (8.2, 15.775), (8.2, 17.725)),
    _rf("HPF_MID", (8.2, 16.75), (6.69, 16.75)),
    _rf("SPLIT_IN", (8.2, 19.275), (8.2, 22.5), (3.5, 27.2), (3.5, 31.325), (4.34, 31.325)),
    _rf("SPLIT_IN", (2.675, 29.3), (3.5, 29.3)),
    _rf("SPLIT_IN", (4.34, 31.325), (5.61, 32.595)),
    _rf("SPLIT_IN", (4.34, 31.325), (5.61, 30.055)),
    _rf("SPLIT_A", (7.19, 32.595), (12.025, 32.595)),
    _rf("SPLIT_B", (7.19, 30.055), (12.025, 30.055)),
    _rf("SPLIT_A", (10.5, 32.595), (10.5, 32.925)),
    _rf("SPLIT_B", (10.5, 30.055), (10.5, 29.725)),
    _rf("ADSB_RF", (13.575, 32.595), (16.05, 32.595)),
    _rf("UAT_RF", (13.575, 30.055), (16.05, 30.055)),
)

# Ground vias inside the large pads under the modules and the charger.
PAD_VIAS = (
    *((GND, 23.94 + x, 39.66 + y) for x in (-0.6, 0.6) for y in (-0.6, 0.6)),
    *((GND, 22.44 + x, 30.45 + y) for x in (-1.6, 0, 1.6) for y in (-1.6, 0, 1.6)),
    *((GND, 20.93 + x, 10.078 + y) for x in (-1.6, 0, 1.6) for y in (-1.6, 0, 1.6)),
    *((GND, 11.5 + x, 71.79 + y) for x in (-1.3, 0, 1.3) for y in (-1.3, 0, 1.3)),
    *((GND, 43.5 + x, 57 + y) for x in (-0.8, 0.8) for y in (-0.8, 0.8)),
)

# Copper for the converters, by hand: short and wide where the current switches.
CONVERTER_TRACKS = (
    # Charger
    Track("VBAT", ((41.54, 55.75), (40.6, 55.75)), 0.25),
    Track("VBAT", ((41.54, 56.25), (41, 56.25), (40.6, 55.9)), 0.25),
    Track("VSYS", ((41.54, 56.75), (41, 56.75), (40.6, 57.1)), 0.25),
    Track("VSYS", ((41.54, 57.25), (40.6, 57.25)), 0.25),
    *(Track(GND, ((41.54, y), (42.6, y)), 0.25) for y in (57.75, 58.25)),
    *(Track(GND, ((x, 55.04), (x, 56.1)), 0.25) for x in (43.75, 44.25)),
    Track("CHG_SW", ((42.25, 58.96), (42.25, 60.2)), 0.25),
    Track("CHG_SW", ((42.75, 58.96), (42.75, 60.2)), 0.25),
    Track(
        "CHG_PMID", ((44.25, 58.96), (44.25, 59.6), (44.4, 59.8), (47.1, 59.8), (47.4, 60.1)), 0.25
    ),
    Track("CHG_PMID", ((47.4, 60.1), (47.8, 60.5), (47.8, 63.4)), 0.5),
    Track("VBUS", ((45.46, 58.25), (46.1, 58.25), (46.7, 57.65), (47.2, 57.3)), 0.3),
    # 5 V converter
    Track("BOOST_SW", ((11.4, 41), (9.8, 41)), 0.35),
    Track("BOOST_SW", ((9.8, 41), (8.6, 41)), 0.9),
    Track("+5V", ((10.75, 41.6), (10.75, 43.4)), 0.4),
    Track("VSYS", ((12.675, 40.75), (12.675, 40.25), (12.85, 39.4), (12.85, 38.2)), 0.25),
    Track("VSYS", ((12.85, 39.4), (13.5, 39.5)), 0.3),
)
CONVERTER_VIAS = (
    *(("VBAT", x, y) for x in (39.8, 40.5) for y in (54.5, 55.2)),
    *(("VBAT", 41.9, y) for y in (71.8, 72.5, 73.2, 73.9)),
    *(("VSYS", x, y) for x in (39.7, 40.4) for y in (58.8, 59.5)),
    *(("VSYS", x, 42.85) for x in (3.8, 4.5, 5.2)),
    ("VSYS", 13.5, 39.5),
    *(("VBUS", x, 56.3) for x in (47.1, 47.8)),
    *(("+5V", x, y) for x, y in ((9.6, 43.1), (9.6, 43.8), (9.9, 46.5), (10.6, 46.5))),
    *(("+5V", x, y) for x in (31.6, 32.3) for y in (59.6, 60.3)),
    *(("+3V3", x, 50.9) for x in (3.6, 4.3, 5)),
    *(("+3V3", 22.2, y) for y in (47.4, 48.1, 48.8)),
    *(("+3V3", 24.6, y) for y in (60, 60.7)),
    *((GND, x, 39.6) for x in (10.2, 10.9, 11.6)),
    *((GND, 47.9, y) for y in (71.8, 72.5, 73.2, 73.9)),
)

ROUTING_FILE = Path(__file__).resolve().parents[1] / "hardware/pocket/routing.json"
_routed_tracks, _routed_vias = airband_block.read_routing(ROUTING_FILE)

TRACKS = _airband_tracks + RF_TRACKS + CONVERTER_TRACKS + _routed_tracks
VIAS = _airband_vias + PAD_VIAS + CONVERTER_VIAS + _routed_vias

_RIGHT, _BOTTOM = BOARD_WIDTH - 0.5, BOARD_HEIGHT - 0.5
_AREA = ((0.5, 0.5), (_RIGHT, 0.5), (_RIGHT, _BOTTOM), (0.5, _BOTTOM))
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
    ("In2.Cu", "+3V3", ((1, 50), (8.4, 50), (8.4, 59.6), (29, 59.6), (29, 80), (1, 80))),
    ("B.Cu", "+3V3", ((21.7, 46.9), (25.6, 46.9), (25.6, 61.6), (21.7, 61.6))),
    (
        *("In2.Cu", "VSYS"),
        (
            *((3.2, 39.4), (5.4, 37.2), (15, 37.2), (15, 53), (41.6, 53)),
            *((41.6, 65), (33, 65), (33, 58.8), (9.4, 58.8), (9.4, 43.4), (3.2, 43.4)),
        ),
    ),
    (
        *("B.Cu", "+5V"),
        (
            *((8, 42.4), (36, 42.4), (36, 62.4), (31, 62.4), (31, 46.2)),
            *((12, 46.2), (12, 47), (8, 47)),
        ),
    ),
    (
        *("B.Cu", "VBAT"),
        ((37.4, 53.9), (41.4, 53.9), (41.4, 70.5), (43.4, 70.5), (43.4, 75.2), (37.4, 75.2)),
    ),
    (
        *("B.Cu", "VBUS"),
        (
            *((46.7, 55.6), (48.6, 55.6), (48.6, 60), (57.6, 60)),
            *((57.6, 70.6), (55, 70.6), (55, 62.6), (46.7, 62.6)),
        ),
    ),
    ("F.Cu", "VBAT", ((38.4, 54.1), (41, 54.1), (41, 56.1), (38.4, 56.1))),
    ("F.Cu", "VBAT", ((40.4, 71.2), (43.4, 71.2), (43.4, 75), (40.4, 75))),
    (
        *("F.Cu", "VSYS"),
        (
            *((38.4, 56.8), (41, 56.8), (41, 61.4), (39.1, 61.4), (39.1, 64.7)),
            *((37.1, 64.7), (37.1, 58.9), (38.4, 58.9)),
        ),
    ),
    ("F.Cu", "VSYS", ((3.4, 39.6), (5.6, 39.6), (5.6, 43.4), (3.4, 43.4))),
    (
        *("F.Cu", "CHG_SW"),
        (
            *((42.1, 59.8), (42.9, 59.8), (42.9, 62.25), (45.3, 62.25), (45.3, 61.1), (46.3, 61.1)),
            *((46.3, 62.7), (43.2, 62.7), (43.2, 64.7), (41.3, 64.7), (41.3, 62), (42.1, 61.2)),
        ),
    ),
    ("F.Cu", "VBUS", ((46.7, 55.9), (48.2, 55.9), (48.2, 57.9), (46.7, 57.9))),
    (
        "F.Cu",
        "+5V",
        ((9.2, 42.7), (11.4, 42.7), (11.4, 46.9), (8.4, 46.9), (8.4, 44.6), (9.2, 44.6)),
    ),
    ("F.Cu", "+5V", ((31.2, 59.2), (33.7, 59.2), (33.7, 61.2), (32.2, 61.8), (31.2, 61.8))),
    (
        "F.Cu",
        "+3V3",
        ((1.2, 50.5), (5.4, 50.5), (5.4, 53.4), (3.4, 53.4), (3.4, 52.7), (1.2, 52.7)),
    ),
    (
        *("F.Cu", "PHONE_5V"),
        (
            *((26.7, 60.4), (29.9, 60.4), (29.9, 61.8), (28.2, 61.8), (28.2, 64.6), (31.7, 64.6)),
            *((31.7, 71), (29.9, 71.2), (29.9, 74.9), (26.9, 74.9), (26.9, 70.6), (29.2, 70.6)),
            *((29.2, 65.4), (26.7, 64.9)),
        ),
    ),
)
SOLID_POWER_PARTS = (
    "U44",
    "U42",
    "L32",
    "L34",
    "J7",
    "J8",
    "C110",
    "C113",
    "C114",
    "C115",
    "C117",
    "C123",
    "C124",
)
SOLID_GROUND_PARTS = (
    *airband_block.SOLID_GROUND_PARTS,
    "J1",
    "J3",
    "TP26",
    "U20",
    "U24",
    "U44",
    "U45",
    "C36",
    "C117",
    "C123",
)

# --- Silkscreen --------------------------------------------------------------

BRAND_LEFT, BRAND_RIGHT = 50.4, 62.4
TRACK_Y = 4.2
TRACK_LINE = (BRAND_LEFT + 0.1, 55.2, 0.2)
TRACK_DOTS = tuple((57.9 + i * 0.84, 0.27 - 0.025 * i) for i in range(6))
ARTWORK = (
    Artwork("skywatch-logo.svg", (BRAND_LEFT + BRAND_RIGHT) / 2, 1.9, BRAND_RIGHT - BRAND_LEFT),
    Artwork("skywatch-aircraft.svg", 56.5, TRACK_Y, 1.8, rotation=90),
)
LABELS = ()

# --- Schematic sheet ---------------------------------------------------------

TITLE = "Skywatch Pocket Receiver"
PAPER = "A1"

# Small parts, down each column, in signal order.
_CHAIN = """
D4 L1 C5 L2 C6 L3 C7 C8 L4 FB1 C9 C10 C11 L5 \
C12 L6 C13 L7 C14 L8 C15 L9 C16 C17 L10
FB2 C18 C19 R24 R23 R22 R28 L14 C37 C38 L15 C20 L11 C21 \
R6 C22 R7 C23 R8 R9 R10 L12 C24 R13 L13
C25 C26 R14 R15 R16 R17 R18 R25 C35 R26 R27 C36 R29 R30 \
FB3 C27 C28 C29 C30 R19 R20 R21 C31 FB4 C32
C33 C34 D21 C60 L20 C61 C100 L30 L31 R101 C101 C102 C103 C104 \
FB5 C62 C63 C64 R41 R42 R43 R98 C93 C94 C95
R99 R100 R31 R32 R91 R92 R33 R34 R90 C90 C91 C92 R39 R40 \
R93 R94 D31 R95 D32 R96 D33 R97 D34 C110 C111
C112 C115 L32 C116 C117 C118 C119 R110 R111 R112 R113 C120 L33 C121 \
R115 R116 C125 L34 C113 C114 C126 R119 R120 R114 C122
C123 C124 R117 R118
"""
_COLUMNS = [line.split() for line in _CHAIN.strip().splitlines()]

SYMBOL_POSITIONS = {
    ref: (380 + 58 * column, 45 + 20 * row)
    for column, refs in enumerate(_COLUMNS)
    for row, ref in enumerate(refs)
} | {
    "J1": (55, 70),
    "U20": (55, 125),
    "U42": (55, 175),
    "J7": (55, 225),
    "U43": (55, 265),
    "U45": (55, 300),
    "U44": (55, 335),
    "J8": (55, 370),
    "SW1": (55, 405),
    "SW2": (55, 430),
    "D30": (55, 455),
    "J3": (55, 485),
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
    **{f"TP{i}": (14 * i - 60, 520 + 15 * (i % 2)) for i in range(20, 27)},
}
SYMBOL_ROTATIONS = {
    ref: 90 for refs in _COLUMNS for ref in refs if ref not in ("D4", "D21") and ref[:2] != "D3"
}
POWER_FLAGS = {
    f"#FLG{index:02}": (net, (40 + 14 * index, 565))
    for index, net in enumerate(
        ("GND", "+3V3", "VBUS", "VSYS", "5V_R", "3V3_LNA", "3V3_MIX", "3V3_CLK", "SW_VDD", "3V3_A"),
        start=1,
    )
}
SHEET_NOTES = (
    ("USB-C, CHARGER, BATTERY, SUPPLIES, PHONE CHARGING", 30, 30),
    ("MAIN CONTROLLER, DRONE REMOTE ID, ADS-B MODULE", 120, 30),
    ("AIRBAND RECEIVER 118 to 137 MHz, receive only", 235, 30),
    (
        "Small parts in signal order, down each column: airband, ADS-B, controllers, supplies",
        372,
        30,
    ),
    ("The aviation receivers have no transmitter. The two ESP32 modules contain radios.", 30, 585),
)
