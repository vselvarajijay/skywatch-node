"""Where everything goes on the board and on the schematic sheet.

Board positions are millimetres from the board's top-left corner, seen from the
top, with the 40-pin header along the top edge. Nothing here needs KiCad.
"""

from dataclasses import dataclass

GND = "GND"
V3V3 = "+3V3"

# --- Board outline -----------------------------------------------------------

BOARD_WIDTH = 65
BOARD_HEIGHT = 22
CORNER_RADIUS = 3
# Where the board's top-left corner sits on KiCad's drawing sheet.
SHEET_ORIGIN = (100, 100)

# Routed slot between the sensor and the rest of the board. It limits the heat
# that reaches the sensor through the copper and the board material.
SLOT_X = 13.5
SLOT_TOP = 10.5
SLOT_BOTTOM = 19
SLOT_WIDTH = 1

# Raspberry Pi mounting hole positions, 58 mm apart.
MOUNTING_HOLES = {"H1": (3.5, 3.5), "H2": (61.5, 3.5)}
MOUNTING_HOLE_FOOTPRINT = "MountingHole:MountingHole_2.7mm_M2.5"
MOUNTING_HOLE_CLEARANCE = 1.5

# --- Header ------------------------------------------------------------------

HEADER_PITCH = 2.54
HEADER_PIN_1 = (8.37, 4.77)


def header_pin_position(pin):
    """Raspberry Pi header pin position, seen from the top of the board.

    Odd pins are the row nearer the middle of the Pi, even pins the row nearer
    its edge.
    """
    x, y = HEADER_PIN_1
    column = (pin - 1) // 2
    return x + column * HEADER_PITCH, y if pin % 2 else y - HEADER_PITCH


# --- Design rules ------------------------------------------------------------

MIN_TRACK = 0.15
MIN_CLEARANCE = 0.15
MIN_EDGE_CLEARANCE = 0.3
MIN_VIA_DIAMETER = 0.5
MIN_DRILL = 0.3
DEFAULT_TRACK = 0.25
NARROW_TRACK = 0.2  # the sensor's 0.65 mm pad pitch needs it
VIA_DIAMETER = 0.6
VIA_DRILL = 0.3

# --- Parts -------------------------------------------------------------------


@dataclass(frozen=True)
class Placement:
    x: float
    y: float
    rotation: float
    label: tuple  # position of the reference text
    bottom: bool = False


# LED pad 1 is the cathode. The lights are rotated so the cathode faces away
# from the header.
PLACEMENTS = {
    "J1": Placement(*HEADER_PIN_1, 270, label=(54, 7.6), bottom=True),
    "U1": Placement(9, 16, 0, label=(5, 14)),
    "C1": Placement(7.25, 19.3, 0, label=(4.6, 20)),
    "C2": Placement(11, 19.3, 0, label=(11, 20.9)),
    "SW1": Placement(19.5, 16, 0, label=(24.2, 18.8)),
    "R4": Placement(18.5, 8.5, 270, label=(19.8, 12.2)),
    "R5": Placement(21.07, 8.5, 270, label=(22.6, 8.0)),
    "C3": Placement(16.3, 8.5, 90, label=(15, 9.4)),
    "R3": Placement(30, 11, 270, label=(32, 11)),
    "D3": Placement(30, 14.5, 90, label=(32, 14.5)),
    "R2": Placement(38, 11, 270, label=(40, 11)),
    "D2": Placement(38, 14.5, 90, label=(40, 14.5)),
    "R1": Placement(46, 11, 270, label=(48, 11)),
    "D1": Placement(46, 14.5, 90, label=(48, 14.5)),
}

# --- Copper ------------------------------------------------------------------


@dataclass(frozen=True)
class Track:
    net: str
    points: tuple
    width: float = DEFAULT_TRACK
    bottom: bool = False


TRACKS = (
    # 3.3 V to the sensor and its two capacitors
    Track(V3V3, ((8.37, 4.77), (8.37, 9.5), (8.675, 9.805), (8.675, 14.975)), NARROW_TRACK),
    Track(
        V3V3,
        (
            (8.37, 9.5),
            (6.475, 11.395),
            (6.475, 19.3),
            (6.475, 20.7),
            (10.225, 20.7),
            (10.225, 19.3),
            (9.325, 18.4),
            (9.325, 17.025),
        ),
    ),
    Track(V3V3, ((8.025, 17.025), (6.475, 17.025))),
    # I2C from the header to the sensor
    Track("SDA", ((10.91, 4.77), (10.91, 8.5), (9.325, 10.085), (9.325, 14.975)), NARROW_TRACK),
    Track("SCL", ((13.45, 4.77), (13.45, 7), (9.975, 10.475), (9.975, 14.975)), NARROW_TRACK),
    # Sensor ground
    Track(GND, ((8.675, 17.025), (8.675, 18.0), (8.025, 18.65), (8.025, 19.3)), NARROW_TRACK),
    Track(GND, ((8.025, 18.65), (7.5, 18.2))),
    Track(GND, ((9.975, 17.025), (11.775, 17.025), (11.775, 19.3))),
    Track(GND, ((8.025, 14.975), (7.5, 14.4))),
    # 3.3 V to the button pull-up, under the header tracks
    Track(V3V3, ((8.37, 4.77), (8.37, 6.6), (18.5, 6.6)), bottom=True),
    Track(V3V3, ((18.5, 6.6), (27.2, 6.6), (28.69, 5.11), (28.69, 4.77)), bottom=True),
    Track(V3V3, ((18.5, 6.6), (18.5, 7.675))),
    # Shutdown button
    Track("BTN_GPIO17", ((21.07, 4.77), (21.07, 7.675))),
    Track("BTN_NODE", ((16.3, 9.275), (16.3, 10.4), (22.5, 10.4), (22.5, 14.125))),
    Track("BTN_NODE", ((16.5, 10.4), (16.5, 14.125))),
    Track("BTN_NODE", ((18.5, 9.325), (18.5, 10.4))),
    Track("BTN_NODE", ((21.07, 9.325), (21.07, 10.4))),
    Track(GND, ((16.3, 7.725), (15.2, 7.725))),
    Track(GND, ((16.5, 17.875), (16.5, 19.4))),
    Track(GND, ((22.5, 17.875), (22.5, 19.4))),
    # Header to the light resistors
    Track(
        "RADIO_GPIO27",
        ((23.61, 4.77), (23.61, 8.0), (24.2, 8.6), (29.4, 8.6), (30, 9.2), (30, 10.175)),
    ),
    Track(
        "ADSB_GPIO22",
        ((26.15, 4.77), (26.15, 7.2), (26.65, 7.7), (37.4, 7.7), (38, 8.3), (38, 10.175)),
    ),
    Track(
        V3V3,
        ((28.69, 4.77), (28.69, 6.4), (29.09, 6.8), (45.4, 6.8), (46, 7.4), (46, 10.175)),
    ),
    # Resistors to lights, lights to ground
    Track("LED_RADIO_A", ((30, 11.825), (30, 13.7125))),
    Track("LED_ADSB_A", ((38, 11.825), (38, 13.7125))),
    Track("LED_PWR_A", ((46, 11.825), (46, 13.7125))),
    Track(GND, ((30, 15.2875), (30, 16.7))),
    Track(GND, ((38, 15.2875), (38, 16.7))),
    Track(GND, ((46, 15.2875), (46, 16.7))),
)

VIAS = (
    (V3V3, 18.5, 6.6),
    # ground at the parts
    (GND, 7.5, 18.2),
    (GND, 11.775, 17.6),
    (GND, 7.5, 14.4),
    (GND, 15.2, 7.725),
    (GND, 16.5, 19.4),
    (GND, 22.5, 19.4),
    (GND, 30, 16.7),
    (GND, 38, 16.7),
    (GND, 46, 16.7),
    # ties between the top and bottom ground areas
    (GND, 26, 14),
    (GND, 34, 14),
    (GND, 42, 14),
    (GND, 52, 9),
    (GND, 52, 19),
    (GND, 62, 12),
    (GND, 62, 19),
    (GND, 26, 20),
)

# The top ground area stops right of the slot, so no copper area surrounds the
# sensor on its own layer.
ZONE_MARGIN = 0.5
TOP_ZONE_LEFT = 14.6
ZONE_CLEARANCE = 0.2
ZONE_MIN_WIDTH = 0.2
THERMAL_GAP = 0.25
THERMAL_SPOKE = 0.3

# --- Silkscreen --------------------------------------------------------------

REFERENCE_TEXT_SIZE = 0.8
REFERENCE_TEXT_THICKNESS = 0.13


@dataclass(frozen=True)
class Label:
    text: str
    x: float
    y: float
    size: float = 1.0
    bottom: bool = False


LABELS = (
    Label("RADIO", 30, 18.8),
    Label("ADS-B", 38, 18.8),
    Label("PWR", 46, 18.8),
    Label("SHUTDOWN", 19.5, 20.9, 0.9),
    Label("PI SENSOR BOARD", 56, 10, 0.8),
    Label("REV A", 56, 11.8),
    Label("3.3V I2C 0x76", 56, 13.6, 0.8),
    Label("1", 6.4, 5.2, 0.9),
    Label("FIT SOCKET THIS SIDE", 38, 12, 1.2, bottom=True),
    Label("PIN 1", 8.4, 7.9, 0.9, bottom=True),
)

# --- Schematic sheet (millimetres on an A4 page) -------------------------------

TITLE = "Pi Airfield Sensor Board"
DATE = "2026-12-24"

SYMBOL_POSITIONS = {
    "J1": (60, 75),
    "U1": (140, 55),
    "C1": (180, 55),
    "C2": (205, 55),
    "SW1": (140, 100),
    "R4": (165, 100),
    "R5": (190, 100),
    "C3": (215, 100),
    "R1": (130, 135),
    "D1": (180, 135),
    "R2": (130, 147),
    "D2": (180, 147),
    "R3": (130, 159),
    "D3": (180, 159),
}
SYMBOL_ROTATIONS = {"R1": 90, "R2": 90, "R3": 90, "D1": 180, "D2": 180, "D3": 180}

# Tell the electrical rules check that these nets are powered from the header.
POWER_FLAGS = {"#FLG01": (V3V3, (235, 55)), "#FLG02": (GND, (255, 55))}

SHEET_NOTES = (
    ("RASPBERRY PI 40-PIN HEADER", 40, 38),
    ("ENCLOSURE SENSOR  I2C address 0x76", 118, 30),
    ("SHUTDOWN BUTTON  active low", 118, 84),
    ("STATUS LIGHTS  about 1.3 mA each", 118, 125),
    (
        "SDA and SCL use the pull-up resistors already fitted on the Raspberry Pi.\\n"
        "The header 5V pins are not used by this board.",
        40,
        112,
    ),
)
