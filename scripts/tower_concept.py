"""Exterior concept for a digital tower: cameras, receivers, compute and weather on one pole.

The cameras watch the runways, the approaches and the area around the airport, not the sky. Four
wide cameras cover the full circle. Four zoom cameras each turn within their own quarter, behind a
fixed dome, so nothing moves on the outside.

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
ANTENNA_LIFT = 420.0  # the crossarm sits above the cameras
WIND_Z = 740.0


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


def electronics_module():
    """Room for the receivers and the compute, with fins to shed their heat."""
    body = facets([(-90, 84), (-78, 100), (118, 100), (130, 88)])
    for index in range(1, SIDES):  # the logo's face stays smooth
        for x in range(-30, 31, 12):
            slot = block(x - 3, -101, x + 3, -94, -68, 108)
            body -= Rot(0, 0, 45 * index) * slot
    return body


def camera_module():
    """Four zoom cameras behind domes, and four wide cameras on the faces between them."""
    body = facets([(146, 100), (158, 122), (236, 122), (290, 50)])
    glass, rims = [], []
    for index in range(SIDES):
        zoom = index % 2 == 0
        radius = 36.0 if zoom else 24.0
        body -= on_face(index, 122, 192, 0, Cylinder(radius + 1, 12))
        hole = Cylinder(radius * (0.9 if zoom else 0.77), 20)
        rim = Cylinder(radius, 9, align=LOW) - hole
        rims.append(on_face(index, 122, 192, 0, Pos(0, 0, -6) * rim))
        if zoom:
            dome = Sphere(radius * 0.88) & Cylinder(radius, 60, align=LOW)
            lift = -4
        else:
            dome = Sphere(radius) & Pos(0, 0, radius * 0.69) * Cylinder(20, 20, align=LOW)
            lift = 3 - radius
        glass.append(on_face(index, 122, 192, 0, Pos(0, 0, lift) * dome))
    return body, Compound(children=rims), Compound(children=glass)


def brim():
    """Shades the horizon cameras. They still see about 30 degrees up."""
    return facets([(224, 168), (228, 168), (242, 112)]) - facets([(200, 100), (260, 100)])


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
    up = Pos(0, 0, ANTENNA_LIFT)
    return up * Compound(children=[arm, *feet]), up * Compound(children=[*tubes, puck])


def light_ring():
    ring = facets([(139, 91), (142, 91)])
    return ring - facets([(130, 85), (150, 85)])


def logo():
    mark = Compound(children=[s for s in import_svg(carrier_case.LOGO) if s.faces()])
    mark = scale(mark, 58 / mark.bounding_box().size.X)
    center = mark.bounding_box().center()
    return Pos(-center.X, -100, 66 - center.Y) * Rot(90) * flat_concept.extrude(mark, 0.3)


def tower():
    import weather_concept  # it uses this module's shapes

    cameras, rims, glass = camera_module()
    arm, tubes = antennas()
    wind = Pos(0, 0, WIND_Z - weather_concept.TOP) * weather_concept.wind()
    return {
        "electronics": ("housing", electronics_module()),
        "neck": ("black_plastic", facets([(128, 82), (148, 82)])),
        "cameras": ("housing", cameras),
        "brim": ("housing", brim()),
        "rims": ("black_steel", rims),
        "glass": ("glass", glass),
        "column": ("pole", Pos(0, 0, 280) * Cylinder(24, WIND_Z - 278, align=LOW)),
        "wind": ("housing", wind),
        "sunshield": ("light_gray", weather_concept.sunshield(110, ANTENNA_LIFT - 48)),
        "pole": ("pole", Pos(0, 0, -2600) * Cylinder(38, 2512, align=LOW)),
        "arm": ("housing", arm),
        "antennas": ("black_plastic", tubes),
        "light": ("light", light_ring()),
        "logo": ("white_plastic", Pos(0, 0, -46) * logo()),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.stl"):
        old.unlink()
    for name, (finish, shape) in tower().items():
        if not shape.is_valid:
            raise SystemExit(f"{name} is not a valid shape")
        path = OUT / f"tower__{name}__{finish}.stl"
        export_stl(shape, path, tolerance=0.1, angular_tolerance=0.15)


if __name__ == "__main__":
    main()
