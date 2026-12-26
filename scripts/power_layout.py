"""Local input bypass connections, in layout.py's board coordinates (mm)."""

from dataclasses import replace

from geometry import GND, Track

# The original short pad-to-via stubs terminate at these vias. Replace only those
# stubs and vias, leaving all unrelated tracks, zone boundaries and rules alone.
_OLD_TAPS = {
    # U41, C95, C94 and the enable network
    ("+3V3", 12.5, 2.5),
    ("+3V3", 9.3, 1.8),
    ("+3V3", 7, 1.9),
    (GND, 10.8, 0.6),
    (GND, 7.8, 1.8),
    (GND, 3.4, 1.9),
    (GND, 7.2, 4.1),
    (GND, 7.2, 5.8),
    # U40 and C92
    ("+3V3", 17.6, 78),
    ("+3V3", 20.2, 78),
    (GND, 17.6, 79.3),
    (GND, 23.4, 78),
    # U47 and C108
    ("+5V", 4.3, 37.9),
    ("+5V", 4.1, 39.9),
    (GND, 2.9, 37.4),
    (GND, 6.4, 38.9),
    # U43 and C120
    ("+5V", 10.7, 50.9),
    ("+5V", 12.1, 51),
    (GND, 9.9, 50.5),
    (GND, 14, 51),
}

# C93 and R98 move west of ANT2. Replace just the front-side end of C5_EN
# back to its existing via. The long bottom-side connection stays as routed.
_OLD_ENABLE = {
    ((9.4, 5.8), (9.2, 5.6), (9.2, 4.8), (9.3, 4.7)),
    ((10.8, 3.9), (10, 3.9), (9.8, 4.1)),
    ((10.5, 22.7), (10.4, 22.6), (10.4, 22.4), (10.1, 22.1), (10.1, 6.4), (9.9, 6.2), (9.8, 6.2)),
}

_TRACKS = (
    # U41. C95 lies parallel to pins 1 and 2 on the module side of ANT2.
    Track("+3V3", ((9.4, 2.76), (12.5, 2.76)), 0.65),
    Track("+3V3", ((9.4, 2.76), (9.4, 3.65)), 0.65),
    Track(GND, ((9.4, 1.35), (10.8, 1.35), (11.35, 1.35)), 0.65),
    Track(GND, ((10.8, 1.35), (10.8, 0.6)), 0.6),
    # Bulk bypass and enable components. Cross the antenna feed at right
    # angles on B.Cu with the In1.Cu ground plane between the signals.
    Track("+3V3", ((7.05, 2.4), (7.05, 1.35)), 0.65),
    Track(GND, ((5.15, 2.4), (4.2, 2.4)), 0.65),
    Track(GND, ((5.575, 4.4), (4.7, 4.4)), 0.5),
    Track(GND, ((5.525, 6.1), (4.7, 6.1)), 0.5),
    Track("C5_EN", ((7.125, 4.4), (7.125, 5.25), (7.125, 6.1)), 0.2),
    Track("C5_EN", ((7.125, 5.25), (10.05, 5.25)), 0.2, bottom=True),
    Track(
        "C5_EN",
        ((11.35, 4.03), (10.4, 4.03), (10.05, 4.38), (10.05, 5.25), (10.05, 22.25), (10.5, 22.7)),
        0.2,
    ),
    # U40. Feed C92 and pin 2 from both ends, returning directly to pin 1.
    Track("+3V3", ((17.6, 78), (20.2, 78), (21.025, 78)), 0.65),
    Track(GND, ((17.6, 79.3), (21.7, 79.3), (23.0, 78), (23.4, 78)), 0.6),
    # U47. Turn C108 so its supply pad faces VIN. The existing EN tap stays.
    Track("+5V", ((3.2, 38.05), (4.3, 38.05), (5.3625, 38.05)), 0.6),
    Track(GND, ((3.2, 39.6), (3.8, 39), (4.15, 39), (6.4, 39)), 0.6),
    # U43. Bridge VIN and C120 directly, retaining both +5V plane taps.
    Track("+5V", ((10.7, 51.55), (12.1, 51.55), (12.95, 51.55)), 0.6),
    Track("+5V", ((10.7, 51.55), (10.7, 50.9)), 0.6),
    Track("+5V", ((12.1, 51.55), (12.1, 51)), 0.6),
    Track(GND, ((8.8625, 50.5), (9.9, 50.5)), 0.6),
    Track(GND, ((14.85, 51), (14, 51)), 0.6),
)

_VIAS = (
    ("+3V3", 12.5, 2.76),
    ("+3V3", 9.4, 3.65),
    ("+3V3", 7.05, 1.35),
    (GND, 10.8, 0.6),
    (GND, 4.2, 2.4),
    (GND, 4.7, 4.4),
    (GND, 4.7, 6.1),
    ("C5_EN", 7.125, 5.25),
    ("C5_EN", 10.05, 5.25),
    ("+3V3", 17.6, 78),
    ("+3V3", 20.2, 78),
    (GND, 17.6, 79.3),
    (GND, 23.4, 78),
    ("+5V", 4.3, 38.05),
    (GND, 4.15, 39),
    (GND, 6.4, 39),
    ("+5V", 10.7, 50.9),
    ("+5V", 12.1, 51),
    (GND, 9.9, 50.5),
    (GND, 14, 51),
)


def apply(placements, tracks, vias):
    """Replace the original breakout stubs and return a fresh layout."""
    placements = placements | {
        "C95": replace(placements["C95"], x=9.4, y=1.985, rotation=90),
        "C94": replace(placements["C94"], x=6.1),
        "C93": replace(placements["C93"], x=6.35),
        "R98": replace(placements["R98"], x=6.35),
        "C108": replace(placements["C108"], y=38.825, rotation=270),
    }
    removed = {
        t
        for t in tracks
        if not t.bottom
        and (
            (len(t.points) == 2 and (t.net, *t.points[-1]) in _OLD_TAPS)
            or (t.net == "C5_EN" and t.points in _OLD_ENABLE)
        )
    }
    if len(removed) != len(_OLD_TAPS) + len(_OLD_ENABLE) or not _OLD_TAPS.issubset(vias):
        raise ValueError("Power fanout has changed. Check the local replacements.")
    return (
        placements,
        tuple(track for track in tracks if track not in removed) + _TRACKS,
        tuple(via for via in vias if via not in _OLD_TAPS) + _VIAS,
    )
