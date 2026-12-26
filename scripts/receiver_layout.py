"""Short local routes for the airband receiver, in board coordinates (mm)."""

from dataclasses import replace

from geometry import Track


def apply(placements, tracks, vias):
    """Replace the U7/U8 bus fanouts and audio runs while preserving the pad map."""
    # Face the enable pull-up towards C90 so both clocks can reach U40
    # above In1 ground, without going behind the module over the +3V3 area.
    placements = placements | {"R90": replace(placements["R90"], x=25.4, y=75.7, rotation=180)}
    replace_all = {
        "CLK_32K",
        "SI_DOUT",
        "I2S_BCLK",
        "I2S_DIN",
        "I2S_FS",
        "RADIO_RST_N",
    }
    old_starts = {
        "SCL": {(42.5, 44.8), (43.4, 45.4), (50.4, 53.6), (39.5, 48.6)},
        "SDA": {(43, 44.5), (46.4, 45.1), (53, 54.4)},
        "LOW_GAIN": {(21.3, 68.4), (30.8, 61.3), (49.7, 43.7)},
        "+5V": {(61.3, 46.5), (59.6, 54.9)},
        "GND": {(48.9, 59.74)},
        "S3_EN": {(22.4, 75.4)},
        "+3V3": {(20.8, 74.8)},
        "LED1": {(33.6, 69.4)},
        "LED3": {(33.8, 70.9)},
    }
    old_vias = {
        ("SCL", 43.4, 45.4),
        ("SCL", 50.4, 53.6),
        ("SCL", 39.5, 48.6),
        ("SDA", 46.4, 45.1),
        ("SDA", 53, 54.4),
        ("SDA", 43.6, 44.5),
        ("+3V3", 20.2, 74.8),
        ("LOW_GAIN", 30.8, 61.3),
        ("LOW_GAIN", 49.7, 43.7),
        ("+5V", 59.6, 54.9),
        ("GND", 48.9, 60.14),
    }
    starts = {(t.net, t.points[0]) for t in tracks}
    expected = {(net, pt) for net, points in old_starts.items() for pt in points}
    if not expected.issubset(starts) or not old_vias.issubset(vias):
        raise ValueError("Check receiver routing against the new breakout positions.")
    lines = []
    holes = [v for v in vias if v[0] not in replace_all and v not in old_vias]
    for track in tracks:
        net = track.net
        if net in replace_all or track.points[0] in old_starts.get(net, ()):
            continue
        if net == "SCL" and track.points[-1] == (39.5, 48.6):
            track = replace(track, points=track.points[:-1] + ((35.1, 48.6), (38.3, 45.4)))
        if net == "SDA" and track.points[-1] == (43.6, 44.5):
            i = track.points.index((26.1, 59.6))
            track = replace(
                track, points=track.points[: i + 1] + ((26.1, 56.5), (38.2, 44.4), (43.85, 44.4))
            )
        lines.append(track)

    def run(net, *pieces, width=0.2, bottom=False):
        """The last point of each intermediate piece is a through via."""
        for i, piece in enumerate(pieces):
            if i:
                last = pieces[i - 1][-1]
                piece = (last, *piece)
                holes.append((net, *last))
            lines.append(Track(net, piece, width, bottom))
            bottom = not bottom

    # Cross the two-wire interface on opposite faces, outside Y1. Approach
    # U7 from the west, then turn south of the package before fanning in.
    holes.append(("SCL", 38.3, 45.4))
    run(
        "SCL",
        ((38.3, 45.4), (43.85, 45.4)),
        ((45, 45.4), (45.6, 46)),
        ((45.6, 50.4), (47.5, 52.3), (47.5, 55.9), (48.2, 56.6), (51.1, 56.6), (51.8, 57.3)),
        ((51.8, 56.6),),
        bottom=True,
    )
    run("SCL", ((42.5, 44.8), (42.5, 45), (42.9, 45.4), (43.85, 45.4)))
    run(
        "SDA",
        ((43, 44.4), (43.85, 44.4), (45.6, 44.4), (46.3, 45.1)),
        ((46.3, 50.3), (48.1, 52.1), (48.1, 55.6), (48.5, 56), (51.6, 56), (52.6, 57)),
        ((53.165, 56.435),),
    )
    holes.append(("SDA", 43.85, 44.4))
    run(
        "CLK_32K",
        ((41.5, 40.64), (41.5, 41.04), (41.3, 41.24)),
        (
            (42.99, 41.24),
            (44.7, 42.95),
            (44.7, 50.75),
            (46.65, 52.7),
            (46.65, 56.35),
            (48.3, 58),
            (50.55, 58),
        ),
        ((51.9, 59.35), (53.6, 59.35)),
    )
    # usb_layout supplies the other half of the reset connection from U40.
    run("RADIO_RST_N", ((41.5, 57.6), (49.05, 57.6), (49.3, 57.35), (49.3, 56.6)))
    run(
        "LOW_GAIN",
        ((21.3, 68.4), (28.8, 60.9), (30.8, 60.9)),
        (
            (30.8, 59.05),
            (31.75, 58.1),
            (38.8, 58.1),
            (46.75, 50.15),
            (46.75, 45.65),
            (48.6, 43.8),
            (49.3, 43.8),
        ),
        ((50.6, 43.8), (51.3, 43.1)),
        bottom=True,
    )
    run(
        "+5V",
        ((61.3, 46.5), (61.65, 46.85), (61.65, 55.4)),
        ((61.1, 55.95), (60.55, 55.95), (56.1, 60.4)),
        width=0.4,
        bottom=True,
    )

    # Escape on the east side and cross between the crystal and USB on
    # the front. Keep the rear-side 5 V pour connected to its via bank.
    run("SI_DOUT", ((58.245, 55.815), (59.15, 55.815), (60.8, 54.165)))
    run(
        "I2S_BCLK",
        ((56.7, 46.69), (57.35, 47.34)),
        ((59.1, 49.09), (59.1, 55.7), (56.1, 58.7), (48, 58.7), (47.7, 58.4)),
        ((45.37, 60.73), (33.73, 60.73)),
        ((33.73, 69.87), (32.9, 70.7)),
        ((28.75, 74.85), (20.45, 74.85), (19.6, 75.7), (18.75, 75.7)),
    )
    run(
        "I2S_DIN",
        ((60.8, 52.515), (59.8, 52.515)),
        ((59.8, 55.9), (56.55, 59.15), (44.2, 59.15)),
        ((31.5, 59.15),),
        ((31.5, 64.85), (30.7, 65.65), (30.7, 67.65), (29.7, 68.65)),
        (
            (29.7, 69.55),
            (28.35, 70.9),
            (22.4, 70.9),
            (21.8, 71.5),
            (20.35, 71.5),
            (19.8, 72.05),
            (19.8, 72.45),
            (19.09, 73.16),
            (18.75, 73.16),
        ),
    )
    run(
        "I2S_FS",
        ((58.2, 46.515), (59.8, 46.515)),
        ((60.65, 47.365), (60.65, 56), (57.1, 59.55), (50.67, 59.55), (50.3, 59.92), (43.1, 59.92)),
        ((32.4, 59.92),),
        ((32.4, 64.95), (31.5, 65.85), (31.5, 70.3), (31.9, 70.7)),
        ((28.35, 74.25), (19.78, 74.25), (19.6, 74.43), (18.75, 74.43)),
    )
    run("S3_EN", ((24.575, 75.7), (21.625, 75.7), (21.025, 76.3), (21.025, 76.7)))
    run("+3V3", ((26.225, 75.7), (27.1, 75.7)), width=0.4)
    holes.append(("+3V3", 27.1, 75.7))
    run(
        "LED1",
        ((33.6, 69.4), (33.3, 69.4), (32.65, 70.05), (31.25, 70.05), (29.7, 71.6), (23.4, 71.6)),
    )
    run(
        "LED3",
        (
            (33.8, 70.9),
            (33.35, 71.35),
            (30.15, 71.35),
            (28.3, 69.5),
            (27.1, 69.5),
            (26.6, 69),
            (17.9, 69),
            (17.7, 68.8),
            (14.4, 68.8),
        ),
        bottom=True,
    )
    # Keep the In1 and In2 return planes tied together beside layer changes.
    holes.extend(
        ("GND", x, y)
        for x, y in (
            (40.45, 41.24),
            (38.9, 46.15),
            (43.85, 43.5),
            (43.95, 46.35),
            (58.95, 47.34),
            (59.85, 51.65),
            (46.9, 58.25),
            (43.5, 58.55),
            (30.1, 58.55),
            (32.96, 60.7),
            (29, 69.1),
            (32.7, 71.94),
        )
    )
    return placements, tuple(lines), tuple(holes)
