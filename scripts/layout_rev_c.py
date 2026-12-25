"""Where everything goes on Rev C. The top 22 mm repeat Rev B, the radio is below.

Same units and names as layout.py. The radio's signal runs up from the antenna
connector, left along the top of the shield, and down to the receiver chip.
The radio's fine routing is in routing.json, next to the KiCad files.
"""

import json
from pathlib import Path

import layout as rev_b
from layout import *  # noqa: F403  everything not named below is the same as on Rev B
from layout import Label, Placement, Track

BOARD_HEIGHT = 56.5
MOUNTING_HOLES = rev_b.MOUNTING_HOLES | {"H3": (3.5, 52.5), "H4": (61.5, 52.5)}

# The slot turns a corner below the sensor, to keep the radio's heat away from it.
SLOTS = (((13.5, 10.5), (13.5, 22.5), (3, 22.5)),)

# JLCPCB's standard 1.6 mm, 4-layer stack, JLC04161H-7628.
COPPER_AND_CORE = (
    ("F.Cu", "copper", 0.035, None),
    ("dielectric 1", "prepreg", 0.2104, 4.4),
    ("In1.Cu", "copper", 0.0152, None),
    ("dielectric 2", "core", 1.065, 4.6),
    ("In2.Cu", "copper", 0.0152, None),
    ("dielectric 3", "prepreg", 0.2104, 4.4),
    ("B.Cu", "copper", 0.035, None),
)

# 50 ohm on the top layer, over the ground on In1 and with ground this far to each side.
# scripts/radio_budget.py calculates it.
RF_TRACK = 0.3
ZONE_CLEARANCE = 0.3

# --- Parts -------------------------------------------------------------------

PLACEMENTS = rev_b.PLACEMENTS | {
    # Antenna connector and first filter
    "J2": Placement(53.34, 54.4, 270, label=None),
    "D4": Placement(53.69, 50.87, 0, label=None),
    "L1": Placement(54.82, 47.1, 0, label=None),
    "C5": Placement(51.86, 47.1, 180, label=None),
    "L2": Placement(53.34, 44.85, 90, label=None),
    "C6": Placement(53.34, 41.87, 90, label=None),
    "L3": Placement(54.82, 39.64, 0, label=None),
    "C7": Placement(51.86, 39.64, 180, label=None),
    "TP1": Placement(51.35, 37.6, 0, label=(51.65, 36.3)),
    # Low-noise amplifier
    "C8": Placement(53.34, 37.4, 90, label=None),
    "U4": Placement(53.99, 34.05, 270, label=(56.1, 34.1)),
    "L4": Placement(54.64, 29.1, 90, label=None),
    "C9": Placement(55.2, 26.85, 0, label=None),
    "C10": Placement(55.2, 25.3, 0, label=None),
    "FB1": Placement(52.2, 26.85, 0, label=None),
    "C11": Placement(53.09, 31.4, 180, label=None),
    "TP2": Placement(51.74, 33.6, 0, label=(51.3, 35.1)),
    # Second filter
    "L5": Placement(50, 29.6, 90, label=None),
    "C12": Placement(50, 33.2, 270, label=None),
    "L6": Placement(47.79, 31.4, 180, label=None),
    "C13": Placement(44.83, 31.4, 180, label=None),
    "L7": Placement(42.6, 29.6, 90, label=None),
    "C14": Placement(42.6, 33.2, 270, label=None),
    # Mixer. L8 and C15 pass the radio band, L9 and C16 block it from the output.
    "L8": Placement(40.38, 31.4, 180, label=None),
    "C15": Placement(37.42, 31.4, 180, label=None),
    "U5": Placement(36.2, 34.2, 270, label=(38.7, 34.3)),
    "L9": Placement(36.95, 37.4, 270, label=None),
    "C16": Placement(38.45, 37.4, 270, label=None),
    "C17": Placement(36.95, 40.4, 270, label=None),
    "TP3": Placement(36.5, 44.9, 0, label=(34.4, 43.6)),
    "L10": Placement(35.45, 37.4, 270, label=None),
    "C18": Placement(35.45, 40.4, 270, label=None),
    "C19": Placement(33.7, 40.6, 270, label=None),
    "FB2": Placement(33.5, 37.2, 270, label=None),
    # Two switches that put a 30 dB pad in the path for strong signals. The signal goes
    # through U9, then the pad or a plain track, then U10.
    "U9": Placement(45.7, 36, 0, label=None),
    "R24": Placement(47.79, 33.4, 0, label=None),
    "R23": Placement(44.82, 33.4, 180, label=None),
    "R22": Placement(42.9, 38.3, 0, label=None),
    "R28": Placement(45.88, 38.3, 0, label=None),
    "U10": Placement(41.2, 36, 180, label=None),
    "C35": Placement(49.2, 35.45, 0, label=None),
    "R25": Placement(36.72, 27.2, 0, label=None),
    "C36": Placement(33.75, 27.2, 0, label=None),
    "R26": Placement(15.19, 46.1, 0, label=None),
    "R27": Placement(16, 47.7, 0, label=None),
    # Intermediate-frequency amplifier and its 10 dB pad
    "C20": Placement(40, 39.25, 270, label=None),
    "U6": Placement(44.05, 42.6, 0, label=(42.1, 40.6)),
    "L11": Placement(48.1, 40.4, 90, label=None),
    "C21": Placement(49.6, 38.6, 270, label=None),
    "R6": Placement(39.7, 27.2, 0, label=None),
    "C22": Placement(41.5, 25.3, 0, label=None),
    "R7": Placement(42.7, 27.2, 0, label=None),
    "C23": Placement(48.1, 44.8, 270, label=None),
    "R8": Placement(48.88, 47.6, 0, label=None),
    "R9": Placement(45.9, 47.6, 180, label=None),
    "R10": Placement(42.92, 47.6, 180, label=None),
    "R11": Placement(39.94, 47.6, 180, label=None),
    "R12": Placement(38.45, 45.1, 270, label=None),
    "TP4": Placement(36.9, 47.6, 0, label=(35.2, 48.3)),
    "SH1": Placement(44.5, 36.5, 0, label=(47, 25.2)),
    # Crystal filter and receiver
    "L12": Placement(28.3, 45.335, 180, label=None),
    "C24": Placement(27.55, 47.57, 270, label=None),
    "FL1": Placement(22.5, 44.1, 180, label=(22.5, 48.1)),
    "R13": Placement(17.42, 41.05, 90, label=None),
    "L13": Placement(17.42, 44.35, 270, label=None),
    "C25": Placement(15.2, 42.83, 180, label=None),
    "U7": Placement(10, 46.3, 180, label=(10, 40.3)),
    "C26": Placement(4.8, 47.7, 180, label=None),
    "R14": Placement(4.8, 41.8, 180, label=None),
    "R15": Placement(16, 50.7, 180, label=None),
    "R16": Placement(16, 49.2, 180, label=None),
    "R17": Placement(10, 53.3, 0, label=None),
    "R18": Placement(4.8, 46.1, 0, label=None),
    # Local oscillator and its 6 dB pad
    "U8": Placement(21.3, 34.5, 0, label=(21.3, 30.6)),
    "Y1": Placement(15.3, 34, 180, label=(15.3, 31.5)),
    "FB3": Placement(21, 38, 0, label=None),
    "C27": Placement(19.6, 31.9, 0, label=None),
    "C28": Placement(24.6, 37.1, 0, label=None),
    "C29": Placement(21, 39.6, 180, label=None),
    "C30": Placement(25.97, 33.5, 0, label=None),
    "R19": Placement(27.5, 35.75, 270, label=None),
    "R20": Placement(28.95, 33.5, 0, label=None),
    "R21": Placement(29.73, 31.25, 90, label=None),
    "C31": Placement(33.75, 31.4, 0, label=None),
    # Supply
    "FB4": Placement(18.4, 54.6, 0, label=None),
    "C33": Placement(21.1, 52.6, 270, label=None),
    "U3": Placement(24.5, 52.6, 0, label=(24.5, 50.2)),
    "C32": Placement(24.6, 55.3, 0, label=None),
    "C34": Placement(27.4, 52.6, 270, label=None),
    "TP5": Placement(29.6, 52.2, 0, label=(29.6, 53.8)),
    "TP6": Placement(32.4, 52.2, 0, label=(32.4, 53.8)),
}

# --- Copper ------------------------------------------------------------------


def _rf(net, *points, width=RF_TRACK):
    return Track(net, points, width)


# The signal path, placed by hand. Everything here stays on the top layer.
RF_TRACKS = (
    _rf("ANT", (53.34, 54.4), (53.34, 45.64)),
    _rf("ANT", (52.64, 47.1), (54.03, 47.1)),
    _rf("BPF1_MID", (53.34, 44.06), (53.34, 42.65)),
    _rf("BPF1_OUT", (53.34, 41.09), (53.34, 38.18)),
    _rf("BPF1_OUT", (52.64, 39.64), (54.03, 39.64)),
    _rf("BPF1_OUT", (53.34, 38.18), (52.4, 38.18), (51.82, 37.6), (51.35, 37.6)),
    _rf("LNA_IN", (53.34, 36.62), (53.34, 34.925)),
    _rf("LNA_OUT", (54.64, 33.175), (54.64, 29.89)),
    _rf("LNA_OUT", (54.64, 31.4), (53.87, 31.4)),
    _rf("BPF2_IN", (52.31, 31.4), (48.58, 31.4)),
    _rf("BPF2_IN", (50, 30.39), (50, 32.42)),
    _rf("BPF2_IN", (51.74, 33.6), (51.74, 31.4)),
    _rf("BPF2_MID", (47, 31.4), (45.61, 31.4)),
    _rf("BPF2_OUT", (44.05, 31.4), (41.17, 31.4)),
    _rf("BPF2_OUT", (42.6, 30.39), (42.6, 32.42)),
    _rf("MIX_RF_LC", (39.59, 31.4), (38.2, 31.4)),
    _rf("MIX_RF", (36.64, 31.4), (36.95, 31.71), (36.95, 33.26), width=0.25),
    _rf("MIX_IF", (36.95, 35.14), (36.95, 36.61), width=0.25),
    _rf("MIX_IF", (36.95, 36.62), (38.45, 36.62)),
    _rf("MIX_IF_LC", (36.95, 38.19), (36.95, 39.62)),
    _rf("MIX_IF_LC", (36.95, 38.18), (38.45, 38.18)),
    _rf("IF1", (36.95, 41.18), (36.95, 42.6), (36.5, 43.05), (36.5, 44.9)),
    # Between C20's pads, then up into U9.
    _rf("IF1", (36.95, 41.18), (37.6, 41.18), (39.53, 39.25), (47.07, 39.25), width=0.25),
    _rf("IF1", (47.07, 39.25), (47.6, 38.72), (47.6, 36.4), (47.2, 36), (46.6, 36), width=0.25),
    _rf("ATT_THRU", (44.8, 36.65), (43.9, 36.65), (43.45, 36.2), (43.45, 35.8), width=0.25),
    _rf("ATT_THRU", (43.45, 35.8), (43, 35.35), (42.1, 35.35), width=0.25),
    _rf("ATT_THRU", (44.8, 36.65), (45.055, 37.1), (45.055, 38.3), width=0.25),
    _rf("ATT_IN", (44.8, 35.35), (44.8, 34.9), (45.645, 34.05), (45.645, 33.4), width=0.25),
    _rf("ATT_IN", (45.645, 33.4), (46.965, 33.4), width=0.25),
    _rf("ATT_OUT", (42.1, 36.65), (42.075, 38.3), width=0.25),
    _rf("ATT_IF", (40.3, 36), (39.6, 36), (39.28, 36.32), (39.28, 37.4), width=0.25),
    _rf("ATT_IF", (39.28, 37.4), (39.28, 37.75), (40, 38.47), width=0.25),
    _rf("IFA_IN", (40, 40.03), (40, 41.8), (40.8, 42.6), (41.98, 42.6)),
    _rf("IFA_IN", (40.8, 42.6), (40.17, 42.6), (38.45, 44.32)),
    _rf("IFA_OUT", (46.12, 42.6), (48.1, 42.6)),
    _rf("IFA_OUT", (48.1, 41.19), (48.1, 44.02)),
    _rf("IFA_PAD", (48.1, 45.58), (48.1, 47.6)),
    _rf("IFA_PAD", (46.69, 47.6), (48.1, 47.6)),
    _rf("IFA_LINK", (45.11, 47.6), (43.71, 47.6)),
    _rf("IFA_LINK", (44.42, 47.6), (44.42, 46.4), (40.73, 46.4), (40.73, 47.6)),
    _rf("IF2", (39.15, 47.6), (34.4, 47.6), (32.135, 45.335), (29.09, 45.335)),
    _rf("IF2", (38.45, 45.88), (38.45, 47.6)),
    _rf("XF_IN", (27.51, 45.335), (25.4, 45.335)),
    _rf("XF_IN", (27.51, 45.335), (27.55, 46.79)),
    _rf("XF_OUT", (19.6, 42.83), (15.98, 42.83)),
    _rf("XF_OUT", (17.42, 41.84), (17.42, 43.56)),
    _rf("AMI", (14.42, 42.83), (14, 42.83), (13.03, 41.86), (12.475, 41.86)),
    _rf("CLK_LO", (23.41, 33.5), (25.19, 33.5), width=0.3),
    _rf("LO_A", (26.75, 33.5), (28.12, 33.5)),
    _rf("LO_A", (27.5, 33.5), (27.5, 34.97)),
    _rf("LO_B", (29.78, 33.5), (31.6, 33.5), (32.97, 32.13), (32.97, 31.4)),
    _rf("LO_B", (29.73, 33.5), (29.73, 32.08)),
    _rf("LO_IN", (34.53, 31.4), (34.53, 31.93), (34.93, 32.33), (35.5, 32.33), width=0.25),
    _rf("LO_IN", (35.5, 32.33), (35.95, 32.78), (35.95, 33.26), width=0.25),
    _rf("MIX_VPOS", (35.95, 35.14), (35.95, 35.6), (35.45, 36.1), (35.45, 36.61), width=0.25),
)

# The middle ground pin of each switch sits between two signals and needs its own way out.
SWITCH_GROUND_TRACKS = (
    Track("GND", ((42.1, 36), (43.03, 36), (43.03, 37.15), (43.2, 37.32)), 0.2),
    Track("GND", ((44.8, 36), (43.86, 36), (43.86, 34.71), (43.7, 34.55)), 0.2),
    Track("GND", ((46.85, 37.35), (46.7, 38.3)), 0.2),  # R28, closed in by the track beside it
)
SWITCH_GROUND_VIAS = (("GND", 43.2, 37.32), ("GND", 43.7, 34.55), ("GND", 46.85, 37.35))

_ROUTING_FILE = Path(__file__).resolve().parents[1] / "hardware/sensor-board-rev-c/routing.json"
_routing = json.loads(_ROUTING_FILE.read_text())

TRACKS = (
    rev_b.TRACKS
    + RF_TRACKS
    + SWITCH_GROUND_TRACKS
    + tuple(
        Track(net, tuple(map(tuple, points)), width, bottom)
        for net, points, width, bottom in _routing["tracks"]
    )
)
VIAS = rev_b.VIAS + SWITCH_GROUND_VIAS + tuple(map(tuple, _routing["vias"]))

# The top and inner ground areas keep out from under the sensor.
_RIGHT, _BOTTOM = 64.5, BOARD_HEIGHT - 0.5
_INNER_AREA = (
    *((0.5, 0.5), (_RIGHT, 0.5), (_RIGHT, _BOTTOM), (0.5, _BOTTOM)),
    *((0.5, 23.6), (14.6, 23.6), (14.6, 9.5), (0.5, 9.5)),
)
GROUND_AREAS = (
    ("F.Cu", ((14.6, 0.5), (_RIGHT, 0.5), *_INNER_AREA[2:6])),
    ("In1.Cu", _INNER_AREA),
    ("In2.Cu", _INNER_AREA),
    ("B.Cu", ((0.5, 0.5), (_RIGHT, 0.5), (_RIGHT, _BOTTOM), (0.5, _BOTTOM))),
)
SOLID_GROUND_PARTS = ("J2", "U4", "U5", "U6", "U9", "U10", "SH1")

# --- Silkscreen --------------------------------------------------------------

_REPLACED = ("SENSOR BOARD  REV B", "I2C 0x41 0x76")
LABELS = tuple(label for label in rev_b.LABELS if label.text not in _REPLACED) + (
    Label("SENSOR BOARD  REV C", rev_b.BRAND_LEFT, 17, 0.85, align_left=True),
    Label("I2C 0x11 0x41 0x60 0x76", rev_b.BRAND_LEFT, 18.8, 0.85, align_left=True),
    Label("TOWER RADIO  118-137 MHz  RECEIVE ONLY", 1.2, 25.4, 0.85, align_left=True),
    Label("ANT", 46.9, 55, 1),
)

# --- Schematic sheet ---------------------------------------------------------

PAPER = "A2"

_CHAIN = """
D4 L1 C5 L2 C6 L3 C7 C8 L4 FB1 C9 C10 C11 L5 C12 L6 C13
L7 C14 L8 C15 L9 C16 C17 L10 FB2 C18 C19 R24 R23 R22 R28 C20 L11
C21 R6 C22 R7 C23 R8 R9 R10 R11 R12 L12 C24 R13 L13
C25 C26 R14 R15 R16 R17 R18 R25 C35 R26 R27 C36 FB3 C27 C28 C29 C30
R19 R20 R21 C31 FB4 C32 C33 C34
"""
_COLUMNS = [line.split() for line in _CHAIN.strip().splitlines()]

SYMBOL_POSITIONS = rev_b.SYMBOL_POSITIONS | {
    ref: (300 + 60 * column, 45 + 20 * row)
    for column, refs in enumerate(_COLUMNS)
    for row, ref in enumerate(refs)
}
SYMBOL_POSITIONS |= {
    "J2": (60, 210),
    "U4": (60, 245),
    "U5": (60, 285),
    "U6": (60, 325),
    "FL1": (60, 362),
    "U3": (150, 210),
    "U8": (150, 255),
    "U7": (150, 310),
    "Y1": (150, 362),
    "SH1": (235, 210),
    "U9": (235, 355),
    "U10": (235, 385),
    **{f"TP{i}": (215 + 8 * i, 260 + 15 * (i % 2)) for i in range(1, 7)},
}
SYMBOL_ROTATIONS = rev_b.SYMBOL_ROTATIONS | {
    ref: 90 for refs in _COLUMNS for ref in refs if ref != "D4"
}

POWER_FLAGS = rev_b.POWER_FLAGS | {
    f"#FLG{index:02}": (net, (215 + 11 * (index - 3), 325))
    for index, net in enumerate(("+5V", "5V_R", "3V3_LNA", "3V3_MIX", "3V3_CLK", "SW_VDD"), start=3)
}

_NOTES = {
    "HOST 40-PIN HEADER  Raspberry Pi 5 or Jetson Orin Nano": "HOST 40-PIN HEADER  Raspberry Pi 5",
    rev_b.SHEET_NOTES[4][0]: "SDA and SCL use the pull-up resistors already fitted on the host.\\n"
    "Header 5V powers the radio. GPIO18, 19 and 20 carry its audio.",
}
SHEET_NOTES = tuple((_NOTES.get(text, text), x, y) for text, x, y in rev_b.SHEET_NOTES) + (
    ("TOWER RADIO, 118 to 137 MHz, receive only", 40, 190),
    ("Signal path from the antenna, down each column", 292, 25),
    ("Fit R12 and remove U6 and R11 to bypass the IF amplifier", 440, 25),
)
