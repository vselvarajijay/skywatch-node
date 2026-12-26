"""Regression checks for the hand-routed Skywatch RF and USB board."""

import math

import artwork
import layout
import pytest
import radio_budget
import rf_layout


def routes(net):
    return [t for t in layout.TRACKS if t.net == net]


def test_wordmark_aligns_with_top_right_bore():
    (mark,) = layout.ARTWORK
    shapes, _ = artwork.polygons(mark)
    assert mark.rotation == 90
    assert min(x for path in shapes for x, _ in path) == pytest.approx(
        layout.MOUNTING_HOLES["H4"][0] - 2.7 / 2
    )
    ys = [y for path in shapes for _, y in path]
    assert max(ys) - min(ys) == pytest.approx(12.5)


def test_trace_angles():
    for track in layout.TRACKS:
        for (x1, y1), (x2, y2) in zip(track.points, track.points[1:]):
            dx, dy = abs(x2 - x1), abs(y2 - y1)
            assert min(dx, dy, abs(dx - dy)) < 0.00001, track


def test_antenna_row():
    for ref, xpos in {"J3": 12, "J4": 32, "J2": 52}.items():
        p = layout.PLACEMENTS[ref]
        assert (p.x, p.y, p.rotation) == (xpos, -4.9, 90)
    for name in ("ANT", "ANT2", "ANT3", "ADSB_RF", "UAT_RF", "IF2"):
        assert routes(name)
        assert all(not t.bottom and t.width == 0.25 for t in routes(name))
        assert all(net != name for net, _, _ in layout.VIAS)
    height, dk = layout.COPPER_AND_CORE[1][2:]
    z = radio_budget.track_impedance(0.25, layout.ZONE_CLEARANCE, height, dk)
    assert z == pytest.approx(50, abs=1)


def test_keepouts_follow_module():
    # Moving this module requires re-projecting both vendor top keepouts.
    p = layout.PLACEMENTS["U24"]
    assert (p.x, p.y, p.rotation) == (22.3, 34.5, 180)
    assert len(rf_layout.ADSBEE_KEEPOUTS) == 2


def test_usb_paths_for_both_plug_orientations():
    def length(sign, row):
        total = 0
        for net in (f"USB_D{sign}", f"USB_D{sign}_C"):
            assert net in rf_layout.CRITICAL and routes(net)
            assert all(n != net for n, _, _ in layout.VIAS)
            for t in routes(net):
                assert not t.bottom
                for a, b in zip(t.points, t.points[1:]):
                    # The positive A contact branches ahead of B6. On D−
                    # the line continues through B7 to the A contact.
                    if row == "B" and t.width == 0.20:
                        continue
                    if row == "A" and sign == "P" and (56.555, 64.85) in (a, b):
                        continue
                    total += math.dist(a, b)
        return total

    for row in ("A", "B"):
        assert length("P", row) == pytest.approx(length("M", row), abs=0.001)
