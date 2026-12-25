"""Read the skywatch logo as polygons. Nothing here needs KiCad.

Handles only what the logo file uses: one path of absolute M, H, V, L, Q and Z.
"""

import re
from xml.etree import ElementTree

from parts import HARDWARE_DIR

LOGO_FILE = HARDWARE_DIR / "skywatch-logo.svg"
CURVE_STEPS = 8  # at the printed size, each step is far below the printer's resolution
NUMBERS_PER_COMMAND = {"M": 2, "L": 2, "H": 1, "V": 1, "Q": 4}


def outlines(path):
    """Return the closed outlines of an SVG path, each a list of (x, y)."""
    result = []
    x = y = 0.0
    for command, text in re.findall(r"([A-Za-z])([^A-Za-z]*)", path):
        if command == "Z":
            continue
        count = NUMBERS_PER_COMMAND[command]  # fails on a command this does not handle
        numbers = [float(number) for number in re.findall(r"-?\d*\.?\d+", text)]
        if len(numbers) != count:
            raise ValueError(f"{command} needs {count} numbers, got {text!r}")
        if command == "M":
            result.append([])
        if command == "Q":
            control_x, control_y, end_x, end_y = numbers
            for step in range(1, CURVE_STEPS):
                t = step / CURVE_STEPS
                a, b, c = (1 - t) ** 2, 2 * t * (1 - t), t**2
                result[-1].append(
                    (a * x + b * control_x + c * end_x, a * y + b * control_y + c * end_y)
                )
            x, y = end_x, end_y
        elif command == "H":
            x = numbers[0]
        elif command == "V":
            y = numbers[0]
        else:
            x, y = numbers
        result[-1].append((x, y))
    return result


def is_hole(outline):
    """The logo draws letters anticlockwise and the holes in them clockwise."""
    doubled_area = sum(
        x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(outline, outline[1:] + outline[:1])
    )
    return doubled_area > 0  # y points down


def logo(centre_x, centre_y, width):
    """Return (letters, holes) in millimetres, placed and scaled for the board."""
    svg = ElementTree.parse(LOGO_FILE).getroot()
    _, _, full_width, full_height = map(float, svg.get("viewBox").split())
    scale = width / full_width
    letters, holes = [], []
    for outline in outlines(svg.find("{*}path").get("d")):
        placed = [
            (centre_x + (x - full_width / 2) * scale, centre_y + (y - full_height / 2) * scale)
            for x, y in outline
        ]
        (holes if is_hole(outline) else letters).append(placed)
    return letters, holes
