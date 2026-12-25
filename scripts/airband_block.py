"""The airband receiver as one block that a board layout can place anywhere.

Positions are millimetres in the block's own frame, seen from the top. The antenna connector
sits on the lower edge, at y = EDGE. The signal runs up from it, left along the top of the
shield, down through the crystal filter, right to the IF amplifier, then out of the shield and
left again to the receiver chip. It needs a 4-layer board with ground on both inner layers.

The block's fine routing is in hardware/radio-board/airband-routing.json, in the same frame.
"""

import json
from dataclasses import replace
from pathlib import Path

from layout import Placement, Track

EDGE = 56.5

# 50 ohm on the top layer, over the ground on In1 and with ground this far to each side.
# scripts/radio_budget.py calculates it.
RF_TRACK = 0.3
ZONE_CLEARANCE = 0.3

PLACEMENTS = {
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
    # Two diodes to ground that limit what a transmitter close by can do to the amplifier
    "D5": Placement(51.48, 42.4, 90, label=None),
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
    "TP3": Placement(48.8, 39.6, 0, label=(49.4, 38.4)),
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
    "R27": Placement(19.6, 47.9, 0, label=None),
    "R26": Placement(19.6, 49.4, 180, label=None),
    # Crystal filter, with a match to 1500 ohm before it and back to 50 ohm after it
    "L14": Placement(40, 39.25, 270, label=None),
    "C37": Placement(42.3, 40.2, 0, label=None),
    "FL1": Placement(36.55, 45.58, 0, label=(36.55, 45.6)),
    "C38": Placement(41.55, 47.2, 270, label=None),
    "L15": Placement(43.07, 45.3, 90, label=None),
    # Intermediate-frequency amplifier. Its output leaves the shield at the bottom, to its
    # 6 dB pad and its supply.
    "C20": Placement(45.4, 41.3, 0, label=None),
    "U6": Placement(47.1, 45.5, 270, label=(44.9, 43.4)),
    "SH1": Placement(44.5, 36.5, 0, label=(47, 25.2)),
    "C23": Placement(45.4, 51.2, 180, label=None),
    "L11": Placement(47.1, 53.42, 270, label=None),
    "C21": Placement(45.5, 53.42, 90, label=None),
    "R8": Placement(43.9, 53.42, 270, label=None),
    "R9": Placement(42.35, 51.2, 180, label=None),
    "R10": Placement(40.9, 53.42, 270, label=None),
    "TP4": Placement(38.9, 51.5, 0, label=(38.9, 53.1)),
    "R6": Placement(43.9, 55.68, 180, label=None),
    "C22": Placement(38, 55.2, 180, label=None),
    "R7": Placement(34.8, 55.4, 180, label=None),
    # Match up to the receiver's input, and the receiver
    "L12": Placement(21.3, 42.83, 180, label=None),
    "C24": Placement(19.3, 45.1, 270, label=None),
    "R13": Placement(17.42, 41.05, 90, label=None),
    "L13": Placement(17.42, 44.35, 270, label=None),
    "C25": Placement(15.2, 42.83, 180, label=None),
    "U7": Placement(10, 46.3, 180, label=(10, 40.3)),
    "C26": Placement(4.8, 47.7, 180, label=None),
    "R14": Placement(4.8, 41.8, 180, label=None),
    # Straps for the level the chip reads at reset
    "R29": Placement(15.19, 47.7, 0, label=None),
    "R30": Placement(15.19, 46.1, 180, label=None),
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

# Parts whose ground pads join the ground areas directly, without thermal gaps.
SOLID_GROUND_PARTS = ("J2", "U4", "U5", "U6", "U9", "U10", "Y1", "SH1")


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
    _rf("BPF1_OUT", (51.48, 41.755), (52.14, 41.095), (53.34, 41.095)),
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
    # Between L14's pads, then up into U9.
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
    _rf("IF1", (47.6, 38.72), (48.48, 39.6), (48.8, 39.6), width=0.25),
    _rf("XF_IN", (40, 40.03), (41.52, 40.2), width=0.25),
    _rf("XF_IN", (40, 40.03), (40, 41.2), (39.03, 42.17), (35.2, 42.17), width=0.25),
    _rf("XF_IN", (35.2, 42.17), (34.3, 43.07), (34.3, 44.31), width=0.25),
    _rf("XF_OUT", (39.45, 46.85), (41.12, 46.85), (41.55, 46.42), width=0.25),
    _rf("XF_OUT", (41.55, 46.42), (42.73, 46.42), (43.07, 46.08), width=0.25),
    _rf("XF_50", (43.07, 44.52), (43.07, 42.4), (44.17, 41.3), (44.62, 41.3)),
    _rf("IFA_IN", (46.18, 41.3), (47.1, 42.22), (47.1, 43.43)),
    _rf("IFA_OUT", (47.1, 47.57), (47.1, 52.66)),
    _rf("IFA_OUT", (47.1, 51.2), (46.08, 51.2)),
    _rf("IFA_PAD", (44.52, 51.2), (43.19, 51.2)),
    _rf("IFA_PAD", (43.9, 51.2), (43.9, 52.62)),
    _rf("IF2", (41.61, 51.2), (30.7, 51.2), (22.33, 42.83), (22.09, 42.83)),
    _rf("IF2", (40.9, 51.2), (40.9, 52.62)),
    _rf("IF_HI", (20.51, 42.83), (15.98, 42.83)),
    _rf("IF_HI", (17.42, 41.84), (17.42, 43.56)),
    _rf("IF_HI", (19.3, 42.83), (19.3, 44.32)),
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

# Ground pins that signals close in need their own way out, first the middle one of each switch.
HAND_GROUND_TRACKS = (
    Track("GND", ((42.1, 36), (43.03, 36), (43.03, 37.15), (43.2, 37.32)), 0.2),
    Track("GND", ((44.8, 36), (43.86, 36), (43.86, 34.71), (43.7, 34.55)), 0.2),
    Track("GND", ((46.85, 37.35), (46.7, 38.3)), 0.2),  # R28
    Track("GND", ((45.5, 52.65), (45.4, 50.5))),  # C21, out between the pads of C23
    Track("GND", ((37.05, 55.2), (37.05, 53.95)), 0.3),  # C22
)
HAND_GROUND_VIAS = (
    ("GND", 43.2, 37.32),
    ("GND", 43.7, 34.55),
    ("GND", 46.85, 37.35),
    ("GND", 45.4, 50.5),
    ("GND", 37.05, 53.95),
)

_ROUTING_FILE = Path(__file__).resolve().parents[1] / "hardware/radio-board/airband-routing.json"


def read_routing(file):
    """Return (tracks, vias) from a routing file."""
    routing = json.loads(file.read_text())
    tracks = tuple(
        Track(net, tuple(map(tuple, points)), width, bottom)
        for net, points, width, bottom in routing["tracks"]
    )
    return tracks, tuple(map(tuple, routing["vias"]))


def placed_at(left, top, quarter_turn=False):
    """Return (placements, tracks, vias) with the block's origin at this point of a board.

    quarter_turn turns the block counter-clockwise, so the antenna connector faces right.
    """
    routed_tracks, routed_vias = read_routing(_ROUTING_FILE)

    def move(position):
        x, y = (position[1], -position[0]) if quarter_turn else position
        return round(x + left, 4), round(y + top, 4)

    placements = {
        ref: replace(
            place,
            x=move((place.x, place.y))[0],
            y=move((place.x, place.y))[1],
            rotation=(place.rotation + 90 * quarter_turn) % 360,
            label=place.label and move(place.label),
        )
        for ref, place in PLACEMENTS.items()
    }
    tracks = tuple(
        replace(track, points=tuple(map(move, track.points)))
        for track in RF_TRACKS + HAND_GROUND_TRACKS + routed_tracks
    )
    vias = tuple((net, *move((x, y))) for net, x, y in HAND_GROUND_VIAS + routed_vias)
    return placements, tracks, vias
