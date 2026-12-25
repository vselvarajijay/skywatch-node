"""Compare two boards and list every physical or electrical difference.

Ignores what does not reach the finished board: ids, file order, library notes.
"""

import argparse
from collections import Counter

import pcbnew

ROUND_MM = 3  # one micrometre


def mm(value):
    return round(pcbnew.ToMM(value), ROUND_MM)


def at(position):
    return (mm(position.x), mm(position.y))


def side(item):
    return "bottom" if item.IsFlipped() else "top"


def net_name(item):
    """KiCad names a deliberately unconnected pad's net. Treat it as no net."""
    name = item.GetNetname()
    return "" if name.startswith("unconnected-") else name


def describe(board):
    """Return {category: Counter of facts}."""
    facts = {
        name: Counter()
        for name in ("parts", "pads", "holes", "outline", "tracks", "zones", "silkscreen")
    }
    for footprint in board.GetFootprints():
        ref = footprint.GetReference()
        name = str(footprint.GetFPID().GetUniStringLibId())
        rotation = round(footprint.GetOrientationDegrees() % 360, 3)
        facts["parts"][(ref, name, at(footprint.GetPosition()), side(footprint), rotation)] += 1
        for pad in footprint.Pads():
            box = pad.GetBoundingBox()
            drill = at(pad.GetDrillSize())
            size = (mm(box.GetWidth()), mm(box.GetHeight()))
            where = at(pad.GetPosition())
            facts["pads"][(ref, pad.GetNumber(), net_name(pad), where, size)] += 1
            if drill != (0, 0):
                facts["holes"][(ref, pad.GetNumber(), where, drill)] += 1
    for shape in board.GetDrawings():
        if isinstance(shape, pcbnew.PCB_TEXT):
            facts["silkscreen"][(shape.GetText(), at(shape.GetPosition()), shape.GetLayer())] += 1
        elif shape.GetShape() == pcbnew.SHAPE_T_POLY:
            corners = shape.GetPolyShape().Outline(0)
            outline = tuple(at(corners.CPoint(i)) for i in range(corners.PointCount()))
            facts["silkscreen"][(outline, shape.GetLayer())] += 1
        elif shape.GetLayer() == pcbnew.Edge_Cuts:
            ends = tuple(sorted((at(shape.GetStart()), at(shape.GetEnd()))))
            is_arc = shape.GetShape() == pcbnew.SHAPE_T_ARC
            middle = at(shape.GetArcMid()) if is_arc else None
            facts["outline"][(ends, middle)] += 1
        else:  # the lines and dots of the flight track
            ends = (at(shape.GetStart()), at(shape.GetEnd()))
            facts["silkscreen"][(ends, mm(shape.GetWidth()), shape.GetLayer())] += 1
    for track in board.GetTracks():
        net = track.GetNetname()
        if isinstance(track, pcbnew.PCB_VIA):
            facts["holes"][("via", net, at(track.GetPosition()), mm(track.GetDrillValue()))] += 1
        else:
            ends = tuple(sorted((at(track.GetStart()), at(track.GetEnd()))))
            layer = board.GetLayerName(track.GetLayer())
            facts["tracks"][(net, ends, mm(track.GetWidth()), layer)] += 1
    for zone in board.Zones():
        outline = zone.Outline().Outline(0)
        corners = tuple(at(outline.CPoint(i)) for i in range(outline.PointCount()))
        facts["zones"][(zone.GetNetname(), board.GetLayerName(zone.GetLayer()), corners)] += 1
    return facts


def differences(old, new):
    """Return one readable line per difference."""
    lines = []
    for category in old:
        for fact in sorted((old[category] - new[category]).elements(), key=repr):
            lines.append(f"{category}: only in old: {fact}")
        for fact in sorted((new[category] - old[category]).elements(), key=repr):
            lines.append(f"{category}: only in new: {fact}")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old")
    parser.add_argument("new")
    args = parser.parse_args()

    old, new = (describe(pcbnew.LoadBoard(path)) for path in (args.old, args.new))
    lines = differences(old, new)
    print("\n".join(lines))
    print("compared", ", ".join(f"{sum(facts.values())} {name}" for name, facts in old.items()))
    print(f"{len(lines)} differences")
    raise SystemExit(bool(lines))


if __name__ == "__main__":
    main()
