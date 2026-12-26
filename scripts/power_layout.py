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

# C93 and R98 stay east of ANT2. Replace just the front-side end of C5_EN
# back to its existing via. The long bottom-side connection stays as routed.
_OLD_ENABLE = {
    ((9.4, 5.8), (9.2, 5.6), (9.2, 4.8), (9.3, 4.7)),
    ((10.8, 3.9), (10, 3.9), (9.8, 4.1)),
    ((10.5, 22.7), (10.4, 22.6), (10.4, 22.4), (10.1, 22.1), (10.1, 6.4), (9.9, 6.2), (9.8, 6.2)),
}

_TRACKS = (
    # U41. C95 lies parallel to pins 1 and 2 on the module side of ANT2.
    Track("+3V3", ((9.45, 2.76), (12.5, 2.76)), 0.65),
    Track("+3V3", ((9.45, 2.76), (9.45, 3.65)), 0.65),
    Track(GND, ((9.45, 1.35), (10.8, 1.35), (11.35, 1.35)), 0.65),
    Track(GND, ((10.8, 1.35), (10.8, 0.6)), 0.6),
    # Move C94 away from ANT2 while keeping its supply via fully inside In2.
    Track("+3V3", ((6.9, 2.4), (6.9, 1.35)), 0.65),
    Track(GND, ((4.85, 2.4), (4.2, 2.4)), 0.65),
    # Shift the enable network toward U41. The trunk necks down beside its pads.
    Track(GND, ((9.625, 5.275), (9.625, 4.45)), 0.45),
    Track(GND, ((9.625, 10.175), (9.625, 11.05)), 0.45),
    Track("C5_EN", ((9.625, 6.825), (9.625, 8.525)), 0.20),
    Track("C5_EN", ((9.625, 7.65), (10.35, 7.65)), 0.20),
    Track(
        "C5_EN",
        ((11.35, 4.03), (10.55, 4.03), (10.35, 4.23), (10.35, 11.55), (10.10, 11.80)),
        0.16,
    ),
    # A short ground trace bridges the narrow pour opening beside C95.
    Track(
        GND,
        ((9.45, 1.35), (8.94, 1.35), (8.71, 1.58), (8.71, 4.15), (9.01, 4.45), (9.625, 4.45)),
        0.17,
    ),
    Track(GND, ((9.45, 1.35), (9.45, 0.68), (9.12, 0.35)), 0.30),
    Track("C5_EN", ((10.10, 11.80), (10.10, 22.30), (10.5, 22.7)), 0.20),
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
    ("+3V3", 9.45, 3.65),
    ("+3V3", 6.9, 1.35),
    (GND, 10.8, 0.6),
    (GND, 4.2, 2.4),
    (GND, 9.625, 4.45),
    (GND, 9.625, 11.05),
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
        "C95": replace(placements["C95"], x=9.45, y=1.985, rotation=90),
        "C94": replace(placements["C94"], x=5.8),
        "C93": replace(placements["C93"], x=9.625, y=6.05, rotation=90),
        "R98": replace(placements["R98"], x=9.625, y=9.35, rotation=270),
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
