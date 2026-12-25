"""Where everything goes on the USB radio board.

Same units and names as layout.py. The board has four areas:

- top left: USB, supply and the microcontroller
- top right: the isolated handheld jack and its push-to-talk cutoff
- bottom left: the airband receiver, one block from airband_block.py
- bottom right: the ADS-B module

The fine routing outside the airband block is in hardware/radio-board/routing.json.
"""

from pathlib import Path

import airband_block
from layout import *  # noqa: F403  everything not named below is the same as on Rev B
from layout import GND, Artwork, Label, Placement, Track
from layout_rev_c import COPPER_AND_CORE  # noqa: F401

BOARD_WIDTH = 100
BOARD_HEIGHT = 68.5
MOUNTING_HOLES = {"H1": (3.5, 3.5), "H2": (96.5, 3.5), "H3": (3.5, 65), "H4": (96.5, 65)}
SLOTS = ()
ZONE_CLEARANCE = airband_block.ZONE_CLEARANCE

AIRBAND_AT = (0, BOARD_HEIGHT - airband_block.EDGE)

# Everything right of this line and above the next one belongs to the handheld radio's side of
# the isolation barrier. No ground area or host signal enters it.
ISOLATED_LEFT = 74.5
HOST_RIGHT = 69
ISOLATED_BOTTOM = 33

_airband_placements, _airband_tracks, _airband_vias = airband_block.placed_at(*AIRBAND_AT)

# --- Parts -------------------------------------------------------------------

PLACEMENTS = _airband_placements | {
    # USB and supply
    "J1": Placement(18, 3.4, 180, label=None),
    "R31": Placement(11, 8.6, 0, label=None),
    "R32": Placement(25.2, 9, 0, label=None),
    "U20": Placement(18, 12.2, 90, label=None),
    "U21": Placement(30.5, 9, 0, label=(30.5, 11.4)),
    "C40": Placement(29.6, 5.4, 0, label=None),
    "C41": Placement(34.4, 8.4, 90, label=None),
    # Microcontroller, its memory and its crystal
    "U22": Placement(18, 23.6, 0, label=(12.3, 28.2)),
    "R33": Placement(18.9, 17.55, 90, label=None),
    "R34": Placement(20.4, 17.55, 90, label=None),
    "U23": Placement(8.6, 13.2, 0, label=(8.6, 13.2)),
    "C42": Placement(14.3, 10.6, 90, label=None),
    "C45": Placement(11.9, 21, 180, label=None),
    "C46": Placement(11.9, 24.6, 180, label=None),
    "C47": Placement(18.2, 28.8, 270, label=None),
    "C48": Placement(24.9, 24.6, 0, label=None),
    "C49": Placement(24.9, 21, 0, label=None),
    "C50": Placement(17.6, 18.1, 90, label=None),
    "C51": Placement(24.9, 19.5, 0, label=None),
    "C52": Placement(19.2, 28.8, 270, label=None),
    "C53": Placement(16.6, 18.1, 90, label=None),
    "C54": Placement(24.9, 18.2, 0, label=None),
    "C55": Placement(24.9, 16.9, 0, label=None),
    "Y2": Placement(17.4, 34.6, 0, label=None),
    "R35": Placement(17.2, 31.3, 180, label=None),
    "C43": Placement(14, 34.8, 90, label=None),
    "C44": Placement(20.8, 34.8, 90, label=None),
    "R36": Placement(5.2, 17.5, 0, label=None),
    "SW1": Placement(5.2, 23, 90, label=None),
    "R37": Placement(24.4, 27.5, 0, label=None),
    "TP7": Placement(26.6, 29.4, 0, label=(26.6, 30.8)),
    "TP8": Placement(23.8, 29.4, 0, label=(23.8, 30.8)),
    "TP9": Placement(29.4, 29.4, 0, label=(29.4, 30.8)),
    "R38": Placement(5.6, 29.6, 180, label=None),
    "D20": Placement(5.6, 31.4, 0, label=None),
    "R39": Placement(10.4, 29, 90, label=None),
    "R40": Placement(8.9, 29, 90, label=None),
    # Push-to-talk: charge pump, inverter, 30 second timer, gate, relay
    "C78": Placement(30.6, 14.4, 0, label=None),
    "D22": Placement(34.4, 14.4, 0, label=None),
    "C79": Placement(37.6, 13.4, 90, label=None),
    "R61": Placement(39.2, 13.4, 90, label=None),
    "U26": Placement(42.4, 13.6, 0, label=(42.4, 16)),
    "C81": Placement(42.4, 11, 0, label=None),
    "U28": Placement(50.6, 11.5, 0, label=(50.6, 11.5)),
    "C82": Placement(50.6, 5, 0, label=None),
    "R62": Placement(56.2, 10.2, 180, label=None),
    "C80": Placement(56.2, 12, 180, label=None),
    "R63": Placement(56.2, 8.4, 180, label=None),
    "D23": Placement(57.2, 5.6, 180, label=None),
    "U27": Placement(50.4, 21.2, 0, label=(50.4, 23.2)),
    "C83": Placement(50.4, 18.8, 180, label=None),
    "R64": Placement(56, 21.2, 0, label=None),
    "R65": Placement(56, 19.4, 0, label=None),
    "D24": Placement(56, 17.4, 180, label=None),
    "R66": Placement(45.4, 21.2, 180, label=None),
    "R67": Placement(45.4, 19.4, 180, label=None),
    "TP10": Placement(61.4, 21.2, 0, label=(61.4, 22.7)),
    "TP11": Placement(61.4, 17.4, 0, label=(61.4, 18.9)),
    "K1": Placement(71.6, 28.6, 0, label=(71.6, 25.6)),
    # Handheld audio
    "T1": Placement(71.8, 8, 180, label=(71.8, 8)),
    "T2": Placement(71.8, 19.4, 180, label=(71.8, 19.4)),
    "U25": Placement(47.4, 28.6, 0, label=(47.4, 28.6)),
    "C72": Placement(52.2, 25.4, 0, label=None),
    "R51": Placement(61.6, 5.8, 0, label=None),
    "R52": Placement(61.6, 7.6, 180, label=None),
    "C70": Placement(61.6, 9.4, 180, label=None),
    "R53": Placement(41.6, 26.4, 180, label=None),
    "C71": Placement(38.2, 26.4, 180, label=None),
    "R54": Placement(61.6, 11.2, 0, label=None),
    "R55": Placement(61.6, 13, 0, label=None),
    "C73": Placement(61.6, 15, 0, label=None),
    "R56": Placement(34.4, 30.2, 0, label=None),
    "C74": Placement(37.4, 31.4, 0, label=None),
    "R57": Placement(37.8, 29.6, 0, label=None),
    "C75": Placement(41.8, 31.2, 180, label=None),
    "C76": Placement(53.6, 28, 0, label=None),
    "R58": Placement(57.4, 28, 0, label=None),
    "R59": Placement(60.8, 29.2, 270, label=None),
    # The handheld's side of the barrier
    "J6": Placement(91.9, 14.5, 90, label=None),
    "FB10": Placement(82, 5.2, 180, label=None),
    "FB11": Placement(82, 9.4, 180, label=None),
    "R50": Placement(82, 7.3, 180, label=None),
    "FB12": Placement(82, 15.4, 180, label=None),
    "FB13": Placement(82, 19.6, 180, label=None),
    "C77": Placement(82, 22.6, 180, label=None),
    "FB14": Placement(82, 26.4, 180, label=None),
    "FB15": Placement(82, 30.2, 180, label=None),
    # ADS-B module, its input filter and its supply
    "U24": Placement(76.5, 47.4, 0, label=(76.5, 47.4)),
    "C61": Placement(85.55, 49.305, 180, label=None),
    "L20": Placement(88.6, 49.305, 0, label=None),
    "C60": Placement(87.05, 51.6, 90, label=None),
    "D21": Placement(87.4, 62.87, 0, label=None),
    "J3": Placement(87.05, 66.4, 270, label=None),
    "FB5": Placement(65, 36.6, 0, label=None),
    "C62": Placement(65, 38.6, 180, label=None),
    "C63": Placement(65, 40.5, 180, label=None),
    "C64": Placement(65, 42.1, 180, label=None),
    "R41": Placement(76.6, 61.2, 0, label=None),
    "R42": Placement(88, 45.6, 0, label=None),
    "R43": Placement(72.6, 61.2, 0, label=None),
    "J5": Placement(63.4, 45.6, 0, label=None),
}

# --- Copper ------------------------------------------------------------------


def _rf(net, *points):
    return Track(net, points, airband_block.RF_TRACK)


RF_TRACKS = (
    _rf("ADSB_RF", (82.75, 49.305), (84.77, 49.305)),
    _rf("HPF_MID", (86.33, 49.305), (87.81, 49.305)),
    _rf("HPF_MID", (87.05, 49.305), (87.05, 50.82)),
    _rf("ANT2", (87.05, 52.38), (87.05, 66.4)),
)

# Ground vias inside the large pads under the microcontroller and the ADS-B module.
PAD_VIAS = (
    *((GND, 18 + x, 23.6 + y) for x in (-0.8, 0.8) for y in (-0.8, 0.8)),
    *((GND, 74.86 + x, 42.24 + y) for x in (-0.6, 0.6) for y in (-0.6, 0.6)),
    *((GND, 76.36 + x, 51.45 + y) for x in (-1.6, 0, 1.6) for y in (-1.6, 0, 1.6)),
)

# Neighbouring supply pins on the microcontroller, joined at their pads.
SUPPLY_TRACKS = (
    Track("+3V3", ((20.6, 20.1625), (20.2, 20.1625)), 0.2),
    Track("+3V3", ((18.6, 20.1625), (18.2, 20.1625)), 0.2),
)

ROUTING_FILE = Path(__file__).resolve().parents[1] / "hardware/radio-board/routing.json"
_routed_tracks, _routed_vias = airband_block.read_routing(ROUTING_FILE)

TRACKS = _airband_tracks + RF_TRACKS + SUPPLY_TRACKS + _routed_tracks
VIAS = _airband_vias + PAD_VIAS + _routed_vias

_RIGHT, _BOTTOM = BOARD_WIDTH - 0.5, BOARD_HEIGHT - 0.5
_AREA = (
    *((0.5, 0.5), (HOST_RIGHT, 0.5), (HOST_RIGHT, ISOLATED_BOTTOM + 1)),
    *((_RIGHT, ISOLATED_BOTTOM + 1), (_RIGHT, _BOTTOM), (0.5, _BOTTOM)),
)
GROUND_AREAS = tuple((layer, _AREA) for layer in ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"))
# 3.3 V on the second inner layer under the digital half only. Under the airband receiver and the
# ADS-B module that layer is ground.
POWER_AREAS = (
    ("In2.Cu", "+3V3", ((1, 1), (66.5, 1), (66.5, 37.8), (60.5, 37.8), (60.5, 33), (1, 33))),
)
SOLID_GROUND_PARTS = (
    *airband_block.SOLID_GROUND_PARTS,
    "J1",
    "J3",
    "U22",
    "Y2",
    "C36",
    "C47",
    "C49",
)

# --- Silkscreen --------------------------------------------------------------

BRAND_LEFT, BRAND_RIGHT = 64.5, 79.5
TRACK_Y = 66.9
TRACK_LINE = (BRAND_LEFT + 0.15, 70.6, 0.25)
TRACK_DOTS = tuple((74.1 + i * 1.04, 0.32 - 0.03 * i) for i in range(6))
ARTWORK = (
    Artwork("skywatch-logo.svg", (BRAND_LEFT + BRAND_RIGHT) / 2, 64, BRAND_RIGHT - BRAND_LEFT),
    Artwork("skywatch-aircraft.svg", 72.1, TRACK_Y, 2.1, rotation=90),
)
LABELS = (
    Label("USB RADIO BOARD  REV A", 32, 1.6, 0.85, align_left=True),
    Label("RECEIVE ONLY", 32, 3.2, 0.85, align_left=True),
    Label("STATUS", 5.6, 33, 0.8),
    Label("BOOT", 5.2, 19, 0.8),
    Label("PTT", 59.2, 17.4, 0.8),
    Label("118-137 MHz", 62.9, 61.95, 0.85),
    Label("1090 MHz", 93, 59.6, 0.85),
    Label("HANDHELD RADIO", 90.5, 24.6, 0.9),
    Label("ISOLATED", 90.5, 26.2, 0.9),
    Label("OTHER ADS-B RECEIVER  3V3 GND TX RX RST 5V", 63.4, 52, 0.8, bottom=True),
)

# --- Schematic sheet ---------------------------------------------------------

TITLE = "Skywatch USB Radio Board"
PAPER = "A1"

_CHAIN = """
D4 L1 C5 L2 C6 L3 C7 C8 L4 FB1 C9 C10 C11 L5 C12 L6 C13 L7 C14 L8 C15 L9 C16 C17 L10
FB2 C18 C19 R24 R23 R22 R28 L14 C37 C38 L15 C20 L11 C21 R6 C22 R7 C23 R8 R9 R10 L12 C24 R13 L13
C25 C26 R14 R15 R16 R17 R18 R25 C35 R26 R27 C36 R29 R30 FB3 C27 C28 C29 C30 R19 R20 R21 C31 FB4 C32
C33 C34 R31 R32 R33 R34 C40 C41 C42 C43 C44 R35 C45 C46 C47 C48 C49 C50 C51 C52 C53 C54 C55 R36 R37
R38 D20 R39 R40 D21 C60 L20 C61 FB5 C62 C63 C64 R41 R42 R43 FB10 FB11 FB12 FB13 FB14 FB15 R50 R51
R52 C70 R53 C71 C72 R54 R55 C73 R56 C74 R57 C75 C76 R58 R59 C77 C78 C79 R61 R62 C80 R63 D23 C81 C82
C83 R64 R65 D24 R66 R67
"""
_COLUMNS = [line.split() for line in _CHAIN.strip().splitlines()]

SYMBOL_POSITIONS = {
    ref: (380 + 62 * column, 45 + 20 * row)
    for column, refs in enumerate(_COLUMNS)
    for row, ref in enumerate(refs)
} | {
    "J1": (55, 70),
    "U20": (55, 125),
    "U21": (55, 155),
    "U22": (160, 95),
    "U23": (55, 190),
    "Y2": (55, 222),
    "SW1": (55, 245),
    "U24": (160, 220),
    "J3": (55, 275),
    "J5": (55, 300),
    "J6": (55, 335),
    "T1": (55, 370),
    "T2": (55, 400),
    "K1": (55, 430),
    "U25": (160, 300),
    "D22": (160, 335),
    "U26": (160, 375),
    "U27": (160, 412),
    "U28": (160, 470),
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
    **{f"TP{i}": (40 + 14 * i, 520 + 15 * (i % 2)) for i in range(1, 12)},
}
SYMBOL_ROTATIONS = {
    ref: 90 for refs in _COLUMNS for ref in refs if ref not in ("D4", "D20", "D21", "D23", "D24")
}

POWER_FLAGS = {
    f"#FLG{index:02}": (net, (40 + 14 * index, 560))
    for index, net in enumerate(
        (
            *("GND", "+5V", "5V_R", "3V3_LNA", "3V3_MIX", "3V3_CLK", "SW_VDD"),
            "3V3_A",
        ),
        start=1,
    )
}

SHEET_NOTES = (
    ("USB, SUPPLY, FLASH, CONNECTORS", 30, 30),
    ("MICROCONTROLLER, ADS-B MODULE, PUSH-TO-TALK CUTOFF", 120, 30),
    ("AIRBAND RECEIVER 118 to 137 MHz, receive only", 235, 30),
    ("Small parts in signal order, down each column: airband, host, ADS-B, handheld", 372, 30),
    ("The board has no transmitter. The jack only closes a contact on the user's radio.", 30, 580),
)
