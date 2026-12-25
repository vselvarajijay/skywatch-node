"""Exterior concept for the airport weather station that goes with the mast unit.

    BOARD=radio python3 scripts/weather_concept.py

Writes build/weather/parts/ for scripts/tower_render.py. A picture only: every sensor is a generic
shape, none has been chosen, and the pole is far shorter than a real wind mast.
Axes: z up the pole, front toward -y, in mm.
"""

from pathlib import Path

import tower_concept
from build123d import Compound, Cylinder, Pos, Rot, export_stl
from carrier_parts import LOW, block

OUT = Path(__file__).resolve().parents[1] / "build/weather/parts"
TOP = 1500.0


def wind():
    """Ultrasonic wind sensor: three posts that listen to each other, with no moving parts."""
    body = Pos(0, 0, TOP) * Cylinder(40, 90, align=LOW)
    body += Pos(0, 0, TOP + 84) * Cylinder(62, 14, align=LOW)
    for index in range(3):
        turn = Rot(0, 0, 120 * index)
        body += turn * Pos(0, -88, TOP + 90) * Cylinder(6, 140, align=LOW)
        body += turn * block(-5, -90, 5, -40, TOP + 86, TOP + 98)
        body += turn * Pos(0, -80, TOP + 222) * Cylinder(11, 16, align=LOW)
    return body


def sunshield(x, z):
    """Stacked plates that shade the temperature and humidity sensor."""
    plates = [Pos(x, 0, z) * Cylinder(20, 150, align=LOW)]
    plates += [Pos(x, 0, z + 18 * index) * Cylinder(58, 7, align=LOW) for index in range(8)]
    plates.append(Pos(x, 0, z + 146) * Cylinder(50, 14, align=LOW))
    first, *rest = plates
    return first.fuse(*rest)


def visibility():
    """Two heads aimed at one patch of air measure how much light fog scatters."""
    z = 1010.0
    bar = block(-300, -16, 300, 16, z, z + 32)
    heads, glass = [], []
    for side in (-1, 1):
        place = Pos(side * 300, -30, z + 16) * Rot(0, 0, side * 38)
        heads.append(place * block(-34, -120, 34, 50, -34, 40))
        heads.append(place * block(-40, -175, 40, 50, 40, 48))
        glass.append(place * Pos(0, -120, 2) * Rot(90) * Cylinder(22, 2, align=LOW))
    return Compound(children=[bar, *heads]), Compound(children=glass)


def cabinet():
    body = Pos(0, -110, 470) * tower_concept.facets([(0, 92), (12, 108), (258, 108), (270, 96)])
    for index in (1, 2, 6, 7):
        for x in range(-30, 31, 12):
            slot = block(x - 3, -109, x + 3, -102, 24, 246)
            body -= Pos(0, -110, 470) * Rot(0, 0, 45 * index) * slot
    return body


def ceilometer():
    """Points a laser straight up to measure cloud height."""
    place = Pos(430, 0, 0)
    body = place * tower_concept.facets([(0, 88), (12, 100), (470, 100), (520, 74)])
    body -= place * Pos(0, 0, 508) * Cylinder(56, 30, align=LOW)
    return body, place * Pos(0, 0, 507) * Cylinder(55, 2, align=LOW)


def rain():
    place = Pos(-430, 0, 0)
    body = place * (Cylinder(34, 300, align=LOW) + Pos(0, 0, 290) * Cylinder(82, 210, align=LOW))
    return body - place * Pos(0, 0, 480) * Cylinder(76, 40, align=LOW)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.stl"):
        old.unlink()
    bar, lenses = visibility()
    ceiling, window = ceilometer()
    ring = Pos(0, -110, 0) * (
        tower_concept.facets([(748, 90), (751, 90)]) - tower_concept.facets([(740, 84), (760, 84)])
    )
    mark = Pos(0, -110 - 8, 540) * tower_concept.logo()
    arm = block(-250, -13, 0, 13, 1246, 1270)
    shown = {
        "pole": ("pole", Cylinder(36, TOP, align=LOW) + Cylinder(110, 14, align=LOW)),
        "wind": ("housing", wind()),
        "arm": ("housing", arm),
        "sunshield": ("white_plastic", sunshield(-230, 1270)),
        "visibility": ("housing", bar),
        "lenses": ("glass", lenses),
        "cabinet": ("housing", cabinet()),
        "neck": ("black_plastic", Pos(0, -110, 736) * Cylinder(80, 16, align=LOW)),
        "light": ("light", ring),
        "logo": ("white_plastic", mark),
        "ceilometer": ("housing", ceiling),
        "window": ("glass", window),
        "rain": ("housing", rain()),
    }
    for name, (finish, shape) in shown.items():
        if not shape.is_valid:
            raise SystemExit(f"{name} is not a valid shape")
        path = OUT / f"weather__{name}__{finish}.stl"
        export_stl(shape, path, tolerance=0.1, angular_tolerance=0.15)
    whole = Compound(children=[shape for _, shape in shown.values()]).bounding_box().size
    print(f"drawn {whole.X:.0f} x {whole.Y:.0f} x {whole.Z:.0f} mm")


if __name__ == "__main__":
    main()
