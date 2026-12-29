"""Make five broken copies of the board in a temporary folder and extract their copper.

Runs in KiCad's Python. The board in hardware/ is only read.

    python3 -m rfaudit.faults <hardware folder> <output folder>
"""

import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pcbnew

from .geometry import extract
from .kicad_checks import rf_rules


def mm(v):
    return pcbnew.FromMM(v)


def wide_trace(board):
    tracks = [t for t in board.GetTracks() if t.GetNetname() == "ANT" and t.GetWidth() == mm(0.25)]
    for track in tracks:
        track.SetWidth(mm(0.40))
    return tracks


def split_ground(board):
    """A 0.6 mm slot in In1, across the longest piece of the J2 feed."""
    feed = max(
        (t for t in board.GetTracks() if t.GetNetname() == "ANT"), key=lambda t: t.GetLength()
    )
    middle = (feed.GetStart() + feed.GetEnd()) / 2
    upright = abs(feed.GetEnd().y - feed.GetStart().y) > abs(feed.GetEnd().x - feed.GetStart().x)
    half = (mm(4), mm(0.3)) if upright else (mm(0.3), mm(4))
    zone = pcbnew.ZONE(board)
    zone.SetIsRuleArea(True)
    zone.SetDoNotAllowCopperPour(True)
    zone.SetDoNotAllowTracks(False)
    zone.SetDoNotAllowVias(False)
    zone.SetDoNotAllowPads(False)
    zone.SetDoNotAllowFootprints(False)
    zone.SetLayer(pcbnew.In1_Cu)
    outline = zone.Outline()
    outline.NewOutline()
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        outline.Append(int(middle.x + sx * half[0]), int(middle.y + sy * half[1]))
    board.Add(zone)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    return [zone]


def removed_filter(board):
    part = board.FindFootprintByReference("FL2")
    board.Delete(part)
    return [part]


def antennas_closer(board):
    part = board.FindFootprintByReference("J3")
    part.Move(pcbnew.VECTOR2I(mm(8), 0))
    return [part]


def clock_harmonic(board):
    """27.25 MHz x 40 is 1090 MHz."""
    part = board.FindFootprintByReference("Y1")
    part.SetValue("27.25MHz")
    return [part]


FAULTS = (wide_trace, split_ground, removed_filter, antennas_closer, clock_harmonic)


def make(change, hardware, out):
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "hardware"
        shutil.copytree(hardware, copy)
        path = next(copy.glob("*.kicad_pcb"))
        board = pcbnew.LoadBoard(str(path))
        if not change(board):
            raise ValueError(f"{change.__name__} changed nothing")
        pcbnew.SaveBoard(str(path), board)
        if change is wide_trace:  # and that KiCad itself enforces audit/rf.kicad_dru
            (out / "rf-rules.json").write_text(json.dumps(rf_rules(copy)))
        (out / f"{change.__name__}.json").write_text(json.dumps(extract(path)))


def main():
    hardware, out = map(Path, sys.argv[1:])
    out.mkdir(parents=True, exist_ok=True)
    n = len(FAULTS)
    with ProcessPoolExecutor(min(n, os.cpu_count())) as pool:
        list(pool.map(make, FAULTS, [hardware] * n, [out] * n))


if __name__ == "__main__":
    main()
