"""Read the brand's vector drawings as polygons. Nothing here needs KiCad.

Handles only what those files use: one path of absolute M, H, V, L, Q, C and Z.
"""

import re
from math import comb, cos, radians, sin
from xml.etree import ElementTree

from parts import HARDWARE_DIR

CURVE_STEPS = 8  # at the printed size, each step is far below the printer's resolution
NUMBERS_PER_COMMAND = {"M": 2, "L": 2, "H": 1, "V": 1, "Q": 4, "C": 6}


def curve(points, t):
    """The point at t, from 0 to 1, on a Bezier curve."""
    degree = len(points) - 1
    weights = [comb(degree, i) * (1 - t) ** (degree - i) * t**i for i in range(degree + 1)]
    return tuple(sum(w * p[axis] for w, p in zip(weights, points)) for axis in (0, 1))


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
        if command in "QC":
            points = [(x, y), *zip(numbers[::2], numbers[1::2])]
            result[-1] += [curve(points, step / CURVE_STEPS) for step in range(1, CURVE_STEPS)]
        if command == "H":
            x = numbers[0]
        elif command == "V":
            y = numbers[0]
        else:
            x, y = numbers[-2:]
        result[-1].append((x, y))
    return result


def signed_area(outline):
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(outline, outline[1:] + outline[:1]))


def polygons(artwork):
    """Return (shapes, holes) in millimetres, placed as geometry.Artwork says."""
    svg = ElementTree.parse(HARDWARE_DIR / artwork.file).getroot()
    left, top, width, height = map(float, svg.get("viewBox").split())
    scale = artwork.width / width
    angle = radians(artwork.rotation)

    def place(x, y):
        x, y = (x - left - width / 2) * scale, (y - top - height / 2) * scale
        return (
            artwork.x + x * cos(angle) - y * sin(angle),
            artwork.y + x * sin(angle) + y * cos(angle),
        )

    drawn = outlines(svg.find("{*}path").get("d"))
    # Holes run the opposite way round from the shapes they are in.
    direction = signed_area(max(drawn, key=lambda outline: abs(signed_area(outline))))
    shapes, holes = [], []
    for outline in drawn:
        is_hole = signed_area(outline) * direction < 0
        (holes if is_hole else shapes).append([place(*corner) for corner in outline])
    return shapes, holes
