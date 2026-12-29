"""Check filled copper on the routing trial, including facts that DRC does not test."""

import csv
import math
import sys
import unittest
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from board import mm, point  # noqa: E402
from parts import BOARD_NAME, HARDWARE_DIR  # noqa: E402
from validate import board_pins  # noqa: E402


class ReturnPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.board = pcbnew.LoadBoard(str(HARDWARE_DIR / f"{BOARD_NAME}.kicad_pcb"))
        cls.vias = [v for v in cls.board.GetTracks() if isinstance(v, pcbnew.PCB_VIA)]

    def ground(self, layer):
        (zone,) = [
            z
            for z in self.board.Zones()
            if z.GetLayer() == layer and z.GetNetname() == "GND" and not z.GetIsRuleArea()
        ]
        return zone.GetFilledPolysList(layer)

    def test_pin_assignments_match_reviewed_rev_d(self):
        with (ROOT / "docs/rf-audit/after/pin-nets.csv").open() as f:
            ref = {
                (r["Reference"], r["Pin"]): None
                if r["Assignment"] == "intentional NC"
                else r["PCB net"]
                for r in csv.DictReader(f)
            }
        self.assertEqual(len(ref), 527)
        # Since that review, FL4 went in between J3 and C60.
        ref |= {("FL4", "1"): "ANT2", ("FL4", "2"): "GND", ("FL4", "3"): "ANT2_LPF"}
        ref |= {("FL4", "4"): "GND", ("C60", "1"): "ANT2_LPF"}
        self.assertEqual(board_pins(self.board), ref)

    def test_back_serial_track_has_immediate_ground(self):
        # Sample the actual width, both edges and the axis at <= 0.025 mm steps.
        # Omit only the two transitions and their ground-plane antipads.
        zone = self.ground(pcbnew.In2_Cu)
        ends = [v.GetPosition() for v in self.vias if v.GetNetname() == "M_SUTX"]
        self.assertEqual(len(ends), 2)
        length = 0
        for t in self.board.GetTracks():
            if (
                isinstance(t, pcbnew.PCB_VIA)
                or t.GetNetname() != "M_SUTX"
                or t.GetLayer() != pcbnew.B_Cu
            ):
                continue
            x, y = t.GetStart()
            dx, dy = t.GetEnd().x - x, t.GetEnd().y - y
            size = math.hypot(dx, dy)
            length += size
            count = math.ceil(size / mm(0.025))
            for i in range(count + 1):
                for offset in (-t.GetWidth() / 2, 0, t.GetWidth() / 2):
                    p = pcbnew.VECTOR2I(
                        round(x + i * dx / count - dy * offset / size),
                        round(y + i * dy / count + dx * offset / size),
                    )
                    if all(math.hypot(p.x - v.x, p.y - v.y) > mm(0.61) for v in ends):
                        self.assertTrue(zone.Contains(p), f"Missing In2 ground at {p}")
        self.assertGreater(length, 0)

    def test_j3_side_ground_and_short_j5_returns(self):
        # Look at the former C5_EN gap in the actual zone fill, not just the zone outline.
        top = self.ground(pcbnew.F_Cu)
        for step in range(140):
            y = 5.72 + step * 0.025
            self.assertTrue(top.Contains(point(8.74, y)), f"J3 return gap at y={y} mm")
        inner = self.ground(pcbnew.In1_Cu)
        ties = [
            v.GetPosition()
            for v in self.vias
            if v.GetNetname() == "GND" and inner.Contains(v.GetPosition())
        ]
        j5 = self.board.FindFootprintByReference("J5")
        shells = [p for p in j5.Pads() if p.GetNetname() == "GND"]
        self.assertEqual(len(shells), 2)
        for pad in shells:
            # Both shell lands are axis-aligned rectangles in the reviewed footprint.
            box = pad.GetBoundingBox()
            nearest = min(
                math.hypot(
                    max(box.GetLeft() - v.x, 0, v.x - box.GetRight()),
                    max(box.GetTop() - v.y, 0, v.y - box.GetBottom()),
                )
                for v in ties
            )
            self.assertLessEqual(nearest, mm(0.61))

    def test_east_and_south_edge_ties_reach_all_four_fills(self):
        # At the two existing board edges, omit FB4, J1, H2 and the U40 end.
        # Require ground beyond the annulus, not just a via at the right point.
        east = [41.2, 43.2, 47.2, 49.2, 51.2, 53.2, 55.2, 57.2, 59.2, 71.8, 73.8]
        row = [point(63, y) for y in east] + [point(x, 80) for x in range(35, 58, 2)]
        self.assert_ground_ties(row)

    def test_u40_return_strips_and_setback(self):
        self.assert_ground_ties(
            [point(x, y) for x in (5.5, 7.5, 9.5, 11.5, 13.5) for y in (75.8, 79.8)]
        )
        inner = self.ground(pcbnew.In2_Cu)
        # Require a ground rim west of the module body and north of the antenna overhang.
        for i in range(141):
            self.assertTrue(inner.Contains(point(1.0, 62.0 + 0.125 * i)))
        for i in range(145):
            self.assertTrue(inner.Contains(point(1.0 + 0.125 * i, 80.15)))

    def assert_ground_ties(self, row):
        ties = {tuple(v.GetPosition()): v for v in self.vias if v.GetNetname() == "GND"}
        layers = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
        fills = [self.ground(layer) for layer in layers]
        for center in row:
            via = ties[tuple(center)]
            self.assertTrue(via.IsLocked())
            self.assertEqual(via.GetDrillValue(), mm(0.30))
            self.assertEqual(via.GetWidth(pcbnew.F_Cu), mm(0.60))
            for i in range(16):
                angle = math.tau * i / 16
                p = pcbnew.VECTOR2I(
                    center.x + round(mm(0.40) * math.cos(angle)),
                    center.y + round(mm(0.40) * math.sin(angle)),
                )
                for zone in fills:
                    self.assertTrue(zone.Contains(p), f"Ground missing beside edge tie at {p}")
