"""Exterior concept for the mast unit of a digital tower: cameras, receivers and antennas.

    BOARD=radio python3 scripts/tower_concept.py

Writes build/tower/parts/ for scripts/tower_render.py. Sizes are first guesses for a picture.
No camera, lens or receiver has been chosen, and nothing here has been checked for fit.
Axes: z up the pole, front toward -y, in mm.
"""

from pathlib import Path

import carrier_case
import flat_concept
from build123d import (
    Compound,
    Cylinder,
    Pos,
    RegularPolygon,
    Rot,
    Sphere,
    export_stl,
    import_svg,
    loft,
    scale,
)
from carrier_parts import LOW, block

OUT = Path(__file__).resolve().parents[1] / "build/tower/parts"
SIDES = 8
ARM = 330.0
ANTENNA_DROP = 960.0  # the tallest antenna ends below the cameras, out of their view
TURRET_LIFT = 24.0


def facets(rings):
    """Stacked eight-sided sections. Each ring is (height, distance from the axis to a face)."""
    body = None
    for (z0, r0), (z1, r1) in zip(rings, rings[1:]):
        faces = [
            Pos(0, 0, z) * RegularPolygon(r, SIDES, major_radius=False, rotation=22.5)
            for z, r in ((z0, r0), (z1, r1))
        ]
        part = loft(faces)
        body = part if body is None else body + part
    return body


def on_face(index, distance, z, tilt, shape):
    """Put a shape that points along z onto one of the eight faces."""
    return Rot(0, 0, 45 * index) * Pos(0, -distance, z) * Rot(90 + tilt) * shape


def radio_module():
    body = facets([(0, 84), (12, 100), (118, 100), (130, 88)])
    for index in range(SIDES):
        if index == 0:
            continue  # the logo's face stays smooth
        for x in range(-30, 31, 12):
            slot = block(x - 3, -101, x + 3, -94, 20, 110)
            body -= Rot(0, 0, 45 * index) * slot
    return body


def camera_module():
    """Eight cameras for the horizon, and four on the upper slope for the sky."""
    body = facets([(146, 100), (158, 122), (232, 122), (274, 80)])
    glass, rims = [], []
    views = [(index, 122.0, 195.0, 0.0, 26.0) for index in range(SIDES)]
    views += [(index, 101.0, 253.0, -45.0, 17.0) for index in range(0, SIDES, 2)]
    for index, distance, z, tilt, radius in views:
        body -= on_face(index, distance, z, tilt, Cylinder(radius + 1, 12))
        rim = Cylinder(radius, 9, align=LOW) - Pos(0, 0, 3) * Cylinder(radius * 0.77, 9, align=LOW)
        rims.append(on_face(index, distance, z, tilt, Pos(0, 0, -6) * rim))
        dome = Sphere(radius) & Pos(0, 0, radius * 0.69) * Cylinder(radius * 0.76, 20, align=LOW)
        glass.append(on_face(index, distance, z, tilt, Pos(0, 0, 3 - radius) * dome))
    return body, Compound(children=rims), Compound(children=glass)


def turret():
    """Zoom camera, thermal camera and signal light on a turning head."""
    base = Pos(0, 0, 264) * Cylinder(66, 22, align=LOW)
    arms = block(-84, -30, -68, 30, 286, 384) + block(68, -30, 84, 30, 286, 384)
    arms += block(-84, -30, 84, 30, 280, 290)
    head = block(-64, -78, 64, 62, 304, 392)
    for x, z in ((-64, 304), (64, 304), (-64, 392), (64, 392)):
        head -= Pos(x, 0, z) * Rot(0, 45) * block(-9, -200, 9, 200, -9, 9)
    holes = ((-30, 350, 27), (32, 366, 17), (32, 326, 15))
    glass = []
    for x, z, radius in holes:
        head -= Pos(x, -78, z) * Rot(90) * Cylinder(radius, 12)
        lens = Pos(x, -73, z) * Rot(90) * Cylinder(radius - 2, 1.5, align=LOW)
        glass.append(lens)
    up = Pos(0, 0, TURRET_LIFT)
    return up * (base + arms), up * head, [up * lens for lens in glass]


def antennas():
    """Mast antennas on a crossarm. The voice antenna is about half a wave long at 127 MHz."""
    arm = block(-ARM - 20, -14, ARM + 20, 14, -76, -48)
    tubes = [
        Pos(-ARM, 0, -48) * Cylinder(11, 1120, align=LOW),
        Pos(ARM, 0, -48) * Cylinder(12, 560, align=LOW),
        Pos(ARM - 110, 0, -48) * Cylinder(8, 300, align=LOW),
    ]
    puck = Pos(-ARM + 120, 0, -48) * (
        Cylinder(9, 60, align=LOW) + Pos(0, 0, 60) * Cylinder(38, 20, align=LOW)
    )
    feet = [
        Pos(x, 0, -52) * Cylinder(17, 50, align=LOW) for x in (-ARM, ARM, ARM - 110, -ARM + 120)
    ]
    down = Pos(0, 0, -ANTENNA_DROP)
    return down * Compound(children=[arm, *feet]), down * Compound(children=[*tubes, puck])


def light_ring():
    ring = facets([(139, 91), (142, 91)])
    return ring - facets([(130, 85), (150, 85)])


def logo():
    mark = Compound(children=[s for s in import_svg(carrier_case.LOGO) if s.faces()])
    mark = scale(mark, 58 / mark.bounding_box().size.X)
    center = mark.bounding_box().center()
    return Pos(-center.X, -100, 66 - center.Y) * Rot(90) * flat_concept.extrude(mark, 0.3)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.stl"):
        old.unlink()
    cameras, rims, glass = camera_module()
    yoke, head, lenses = turret()
    arm, tubes = antennas()
    pole = Pos(0, 0, -2600) * Cylinder(38, 2602, align=LOW)
    necks = facets([(128, 82), (148, 82)]) + facets([(272, 62), (290, 62)])
    shown = {
        "radio": ("housing", radio_module()),
        "cameras": ("housing", cameras),
        "rims": ("black_steel", rims),
        "glass": ("glass", glass),
        "yoke": ("housing", yoke),
        "head": ("housing", head),
        "zoom": ("glass", lenses[0]),
        "thermal": ("thermal", lenses[1]),
        "signal": ("lamp_glass", lenses[2]),
        "necks": ("black_plastic", necks),
        "pole": ("pole", pole),
        "arm": ("housing", arm),
        "antennas": ("black_plastic", tubes),
        "light": ("light", light_ring()),
        "logo": ("white_plastic", logo()),
    }
    for name, (finish, shape) in shown.items():
        if not shape.is_valid:
            raise SystemExit(f"{name} is not a valid shape")
        export_stl(
            shape, OUT / f"mast__{name}__{finish}.stl", tolerance=0.1, angular_tolerance=0.15
        )
    size = Compound(children=[s for n, (_, s) in shown.items() if n != "pole"]).bounding_box().size
    print(f"mast unit without pole: {size.X:.0f} x {size.Y:.0f} x {size.Z:.0f} mm")


if __name__ == "__main__":
    main()
