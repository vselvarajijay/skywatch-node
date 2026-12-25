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

# Each slot is its corner points along the middle of the cut.
SLOTS = (((SLOT_X, SLOT_TOP), (SLOT_X, SLOT_BOTTOM)),)

# --- Header ------------------------------------------------------------------

# Pin 1, matching the Raspberry Pi. scripts/validate.py checks the result
# against the official drawing.
HEADER_PIN_1 = (8.37, 4.77)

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
    label: tuple | None  # position of the reference text, or None to leave it off the print
    bottom: bool = False


# LED pad 1 is the cathode. The lights are rotated so the cathode faces away
# from the header.
PLACEMENTS = {
    "J1": Placement(*HEADER_PIN_1, 270, label=(54, 7.6), bottom=True),
    "U1": Placement(9, 16, 0, label=(5, 14)),
    "C1": Placement(7.25, 19.3, 0, label=(4.6, 20)),
    "C2": Placement(11, 19.3, 0, label=(11, 20.9)),
    # Turned so that power and I2C enter at the top and the lights leave at the bottom.
    "U2": Placement(26.2, 11.8, 90, label=(24.3, 15.8)),
    "C4": Placement(26.2, 7.5, 0, label=(28.4, 8.3)),
    "SW1": Placement(19.5, 16, 0, label=(24.2, 18.8)),
    "R4": Placement(18.5, 8.5, 270, label=(19.8, 12.2)),
    "R5": Placement(21.07, 8.5, 270, label=(22.6, 8.0)),
    "C3": Placement(16.3, 8.5, 90, label=(15, 9.4)),
    "R3": Placement(30, 11, 270, label=(32, 11)),
    "D3": Placement(30, 14.5, 90, label=(32, 14.5)),
    "R2": Placement(36, 11, 270, label=(38, 11)),
    "D2": Placement(36, 14.5, 90, label=(38, 14.5)),
    "R1": Placement(42, 11, 270, label=(44, 11)),
    "D1": Placement(42, 14.5, 90, label=(44, 14.5)),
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
    # 3.3 V and I2C to the expander
    Track(V3V3, ((24.6, 6.6), (25.425, 7.425))),
    Track(V3V3, ((25.425, 7.5), (25.225, 7.7), (25.225, 9.6875))),
    Track("SCL", ((11.85, 8.6), (26.9, 8.6), (26.9, 11.4)), NARROW_TRACK, bottom=True),
    Track("SCL", ((26.9, 11.4), (26.525, 11.025), (26.525, 9.6875)), NARROW_TRACK),
    Track("SDA", ((10.01, 9.4), (25.5, 9.4), (25.5, 11.4)), NARROW_TRACK, bottom=True),
    Track("SDA", ((25.5, 11.4), (25.875, 11.025), (25.875, 9.6875)), NARROW_TRACK),
    Track(GND, ((27.175, 13.9125), (28.2, 13.9125))),
    # Shutdown button
    Track("BTN_NODE", ((16.3, 9.275), (16.3, 10.4), (22.5, 10.4), (22.5, 14.125))),
    Track("BTN_NODE", ((16.5, 10.4), (16.5, 14.125))),
    Track("BTN_NODE", ((18.5, 9.325), (18.5, 10.4))),
    Track("BTN_NODE", ((21.07, 9.325), (21.07, 10.4))),
    Track(
        "BUTTON_N",
        (
            (21.07, 7.675),
            (23.3, 7.675),
            (23.9, 8.275),
            (23.9, 13.3125),
            (24.5, 13.9125),
            (25.225, 13.9125),
        ),
    ),
    Track(GND, ((16.3, 7.725), (15.2, 7.725))),
    Track(GND, ((16.5, 17.875), (16.5, 19.4))),
    Track(GND, ((22.5, 17.875), (22.5, 19.4))),
    # 3.3 V to the light resistors
    Track(
        V3V3,
        ((28.69, 4.77), (28.69, 6.4), (29.09, 6.8), (41.4, 6.8), (42, 7.4), (42, 10.175)),
    ),
    Track(V3V3, ((30, 6.8), (30, 10.175))),
    Track(V3V3, ((36, 6.8), (36, 10.175))),
    # Resistors to lights. PWR goes to ground, the others to the expander.
    Track("LED_RADIO_A", ((30, 11.825), (30, 13.7125))),
    Track("LED_ADSB_A", ((36, 11.825), (36, 13.7125))),
    Track("LED_PWR_A", ((42, 11.825), (42, 13.7125))),
    Track(
        "RADIO_LIGHT_N",
        ((26.525, 13.9125), (26.525, 14.9), (26.9125, 15.2875), (30, 15.2875)),
    ),
    Track(
        "ADSB_LIGHT_N",
        (
            (25.875, 13.9125),
            (25.875, 15.7),
            (26.475, 16.3),
            (35.4, 16.3),
            (36, 15.7),
            (36, 15.2875),
        ),
    ),
    Track(GND, ((42, 15.2875), (42, 16.7))),
)

VIAS = (
    (V3V3, 18.5, 6.6),
    (V3V3, 24.6, 6.6),
    ("SCL", 11.85, 8.6),
    ("SCL", 26.9, 11.4),
    ("SDA", 10.01, 9.4),
    ("SDA", 25.5, 11.4),
    # ground at the parts
    (GND, 7.5, 18.2),
    (GND, 11.775, 17.6),
    (GND, 7.5, 14.4),
    (GND, 15.2, 7.725),
    (GND, 16.5, 19.4),
    (GND, 22.5, 19.4),
    (GND, 28.2, 13.9125),
    (GND, 42, 16.7),
    # ties between the top and bottom ground areas
    # kept clear of the logo and the text, so that no hole interrupts a letter
    (GND, 33, 8.2),
    (GND, 39, 8.2),
    (GND, 57, 8),
    (GND, 62, 8.5),
    (GND, 43.5, 20.7),
    (GND, 63.5, 20.7),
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


def _area(left):
    right, bottom = BOARD_WIDTH - ZONE_MARGIN, BOARD_HEIGHT - ZONE_MARGIN
    return ((left, ZONE_MARGIN), (right, ZONE_MARGIN), (right, bottom), (left, bottom))


# Areas of another net that take priority over the ground area on their layer.
POWER_AREAS = ()
GROUND_AREAS = (("B.Cu", _area(ZONE_MARGIN)), ("F.Cu", _area(TOP_ZONE_LEFT)))
# Parts whose ground pads join the ground area directly, without thermal gaps.
SOLID_GROUND_PARTS = ()
# Parts whose pads join the supply areas directly, because they carry the most current.
SOLID_POWER_PARTS = ()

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
    align_left: bool = False  # x is the text's left edge, not its centre


# The brand area on the top, right of the lights.
BRAND_LEFT = 47.3
BRAND_RIGHT = 62.3

LABELS = (
    Label("RADIO", 30, 18.8, 0.9),
    Label("ADS-B", 36, 18.8, 0.9),
    Label("PWR", 42, 18.8, 0.9),
    Label("SHUTDOWN", 19.5, 20.9, 0.9),
    Label("SENSOR BOARD  REV B", BRAND_LEFT, 17, 0.85, align_left=True),
    Label("I2C 0x41 0x76", BRAND_LEFT, 18.8, 0.85, align_left=True),
    Label("1", 6.4, 5.2, 0.9),
    Label("FIT SOCKET THIS SIDE", 38, 12, 1.2, bottom=True),
    Label("PIN 1", 8.4, 7.9, 0.9, bottom=True),
)


@dataclass(frozen=True)
class Artwork:
    """A vector drawing from the board's folder, printed on the top and placed by its centre."""

    file: str
    x: float
    y: float
    width: float
    rotation: float = 0


# Under the logo, the brand's flight track: a solid line for where an aircraft
# has been, then shrinking dots for where it is forecast to go.
TRACK_Y = 14.4
TRACK_LINE = (BRAND_LEFT + 0.15, 53.4, 0.25)  # start, end, width
TRACK_DOTS = tuple((56.9 + i * 1.04, 0.32 - 0.03 * i) for i in range(6))  # x, radius

ARTWORK = (
    Artwork("skywatch-logo.svg", (BRAND_LEFT + BRAND_RIGHT) / 2, 11.2, BRAND_RIGHT - BRAND_LEFT),
    Artwork("skywatch-aircraft.svg", 54.9, TRACK_Y, 2.1, rotation=90),
)

# --- Finish ------------------------------------------------------------------

# Black is the closest standard colour to the brand's ink, #11131C.
SOLDER_MASK_COLOR = "Black"
SILKSCREEN_COLOR = "White"

# KiCad's standard 1.6 mm, 2-layer stack: (name, type, thickness, relative permittivity)
COPPER_AND_CORE = (
    ("F.Cu", "copper", 0.035, None),
    ("dielectric 1", "core", 1.51, 4.5),
    ("B.Cu", "copper", 0.035, None),
)

# --- Schematic sheet (millimetres on an A4 page) -------------------------------

TITLE = "Skywatch Sensor Board"
DATE = "2026-12-24"
PAPER = "A4"

SYMBOL_POSITIONS = {
    "J1": (60, 75),
    "U1": (140, 55),
    "U2": (65, 151),
    "C4": (105, 151),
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
    ("HOST 40-PIN HEADER  Raspberry Pi 5 or Jetson Orin Nano", 40, 38),
    ("ENCLOSURE SENSOR  I2C address 0x76", 118, 30),
    ("SHUTDOWN BUTTON  low when pressed", 118, 84),
    ("STATUS LIGHTS  about 1.3 mA each. The expander turns a light on by pulling low.", 118, 125),
    (
        "SDA and SCL use the pull-up resistors already fitted on the host.\\n"
        "The header 5V and GPIO pins are not used by this board.",
        40,
        112,
    ),
    ("LIGHT AND BUTTON EXPANDER  I2C address 0x41", 40, 121),
)
