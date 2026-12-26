"""Front-layer USB channel and local escapes, in layout.py board coordinates."""

from dataclasses import replace
from math import sqrt

from geometry import GND, Track

# Edge-coupled F.Cu over In1.Cu, 0.1855 mm dielectric (Dk 4.74),
# 35 um copper, 0.30 mm coplanar ground clearance.  See impedance notes.
WIDTH = 0.25
GAP = 0.20
PITCH = WIDTH + GAP
BEND = sqrt(2) - 1

_USB = {"USB_DP", "USB_DM", "USB_DP_C", "USB_DM_C"}
_RETIRED = {
    (GND, 50.3, 65.3),  # U20
    ("+5V", 52.5, 65.2),
    ("+5V", 55.4, 63.4),
    ("CC2", 54.9, 64.5),  # J1
    ("+3V3", 21, 60),  # R93
    ("LED4", 35, 63.2),
}


def _keep(track):
    if track.net in _USB or track.net == "LED4":
        return False
    if track.net == "BUTTON_N" and track.points[0] in {(23.2, 60.2), (22.3, 65.8)}:
        return False
    return not any((track.net, *point) in _RETIRED for point in track.points)


def _pair(placements):
    # Shift the lower 27 ohm part by the difference in length of the two
    # 45 degree fanouts from U40. Compensate on the other pads by choosing
    # the pair centre that gives identical paths through the ESD package.
    offset = round((1.5 - 1.27) * BEND, 6)
    placements["R33"] = replace(placements["R33"], x=21.4, y=62.4)
    placements["R34"] = replace(placements["R34"], x=21.4 + offset, y=63.9)
    placements["U20"] = replace(placements["U20"], x=51.60, y=65.6, rotation=180)

    for sign, ref, net, y0 in ((-1, "R33", "USB_DP", 63.0), (1, "R34", "USB_DM", 64.27)):
        r = placements[ref]
        y = round(63.035 + sign * PITCH / 2, 6)
        y2 = round(65.6 + sign * PITCH / 2, 6)
        esd_y = round(65.6 + sign * 0.95, 6)
        j_y = round(65.6 + sign * 0.75, 6)
        # Exact parallel offset of a 45 degree bend, including its mitres.
        bend_x = round(44.4 - sign * BEND * PITCH / 2, 6)
        yield Track(
            net, ((18.75, y0), (19.60, y0), (19.60 + abs(y0 - r.y), r.y), (r.x - 0.825, r.y)), WIDTH
        )
        yield Track(
            net + "_C",
            (
                (r.x + 0.825, r.y),
                (22.95, r.y),
                (22.95 + abs(y - r.y), y),
                (bend_x, y),
                (bend_x + 2.565, y2),
                (48.25, y2),
                (48.975, esd_y),
                (50.4625, esd_y),
                (52.7375, esd_y),  # U20 4→3 or 6→1
                (53.55, esd_y),
                (53.75, j_y),
                (55.50, j_y),
                (56.555, j_y),
            ),
            WIDTH,
        )

    # J1's interleaved contacts require opposite-side ties. The small return
    # on the A6 branch matches the extra travel through and around B7 to A7.
    # Both plug orientations are matched from the tee to the pad centres.
    left = round(55.50 - (57.60 - 56.555) - 0.10 * (2 - sqrt(2)), 6)
    yield Track(
        "USB_DP_C",
        (
            (55.50, 64.85),
            (55.50, 65.05),
            (55.25, 65.30),
            (left + 0.175, 65.30),
            (left, 65.475),
            (left, 65.675),
            (left + 0.175, 65.85),
            (56.555, 65.85),
        ),
        0.2,
    )
    yield Track(
        "USB_DM_C",
        (
            (56.555, 66.35),
            (57.4, 66.35),
            (57.6, 66.15),
            (57.6, 65.55),
            (57.4, 65.35),
            (56.555, 65.35),
        ),
        0.2,
    )


def apply(placements, tracks, vias):
    """Run after digital clock routing, which provides the reset handoff."""
    placements = placements.copy()
    tracks = tuple(t for t in tracks if _keep(t)) + tuple(_pair(placements))
    vias = tuple(v for v in vias if v[0] not in _USB and v not in _RETIRED)
    tracks += (
        Track(GND, ((52.7375, 65.6), (53.80, 65.6)), 0.4),
        Track("+5V", ((50.4625, 65.6), (51.6, 65.6)), 0.4),
        Track("+5V", ((51.6, 65.6), (51.6, 62.5)), 0.4, bottom=True),
        Track("+5V", ((56.555, 63.15), (55.4, 63.15)), 0.4),
        Track("CC2", ((56.555, 63.85), (54.4, 63.85)), 0.2),
        Track("CC2", ((54.4, 63.85), (54.4, 67.8), (53.5, 68.7), (53.5, 71.4)), 0.2, bottom=True),
    )
    vias += ((GND, 53.80, 65.6), ("+5V", 51.6, 65.6), ("+5V", 55.4, 63.15), ("CC2", 54.4, 63.85))

    # Bring the pull-up down to SW2. This avoids another layer crossing
    # and leaves the switch and the indicator LEDs fixed.
    placements["R93"] = replace(placements["R93"], x=29.70, y=66.45, rotation=90)
    tracks += (
        Track("+3V3", ((29.70, 67.275), (28.5, 67.275)), 0.30),
        Track("BUTTON_N", ((22, 65.625), (28, 65.625), (29.70, 65.625)), 0.2),
        Track(
            "LED4",
            (
                (16.8, 61.2),
                (17.4, 60.6),
                (18.8, 60.6),
                (19.5, 59.9),
                (20, 59.9),
                (21, 58.9),
                (27.3, 58.9),
                (29.88, 61.48),
                (37.3, 61.48),
            ),
            0.2,
        ),
        Track(
            "LED4",
            ((37.3, 61.48), (39.62, 63.8), (45.2, 63.8), (49.5, 68.1), (49.5, 68.4)),
            0.2,
            bottom=True,
        ),
        Track("LED4", ((49.5, 68.4), (48.825, 69.075), (48.825, 69.3)), 0.2),
        Track(
            "RADIO_RST_N",
            (
                (18.75, 71.89),
                (19.25, 71.89),
                (20.44, 70.70),
                (22.05, 70.70),
                (24.70, 68.05),
                (30.10, 68.05),
                (32.65, 65.5),
                (34.5, 65.5),
            ),
            0.2,
        ),
        Track("RADIO_RST_N", ((34.5, 65.5), (34.5, 63.3), (40.2, 57.6)), 0.2, bottom=True),
        Track("RADIO_RST_N", ((40.2, 57.6), (41.5, 57.6)), 0.2),
    )
    vias += (
        ("+3V3", 28.5, 67.275),
        (GND, 27.55, 61.2),
        (GND, 38.8, 61.9),
        ("LED4", 37.3, 61.48),
        ("RADIO_RST_N", 34.5, 65.5),
        ("RADIO_RST_N", 40.2, 57.6),
    )
    return placements, tracks, vias
