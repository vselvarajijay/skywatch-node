"""Cut one antenna feed out of a temporary board copy and write gerber2ems inputs.

    python3 -m rfaudit.crop_feed <board.kicad_pcb> <output folder>

The connector's center pad and the first part's pad are removed at the ports, so the result is
the trace with its bends, ground fill, vias and the ESD part's bare pad. The connector itself
is not in it. Runs in any KiCad 9 Python.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pcbnew

from .geometry import stackup

# net: connector pad, port 1 and 2 as (x, y, direction the wave travels), box. KiCad mm.
FEEDS = {
    "ANT": ("J2", (152.0, 96.75, "down"), (152.835, 106.9, "up"), (148.6, 94, 156.4, 109.5)),
    "ANT2": ("J3", (112.0, 96.75, "down"), (108.2, 105.7, "up"), (105, 94, 115.5, 108.1)),
    "ANT3": ("J4", (132.0, 96.75, "down"), (126.6, 98.0, "right"), (123.5, 94, 135.5, 101)),
}
TURN = {"up": 0, "left": 90, "down": 180, "right": 270}  # gerber2ems README, port table


def mm(v):
    return pcbnew.FromMM(float(v))


def point(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def beyond(item_at, port):
    """Is this point behind the port, on the side the wave does not travel to?"""
    x, y, way = port
    left, below = item_at[0] - x, item_at[1] - y
    return {"down": below < 0, "up": below > 0, "right": left < 0, "left": left > 0}[way]


def crop(path, net, out):
    connector, one, two, (x0, y0, x1, y1) = FEEDS[net]
    board = pcbnew.LoadBoard(str(path))
    box = pcbnew.BOX2I(point(x0, y0), pcbnew.VECTOR2I(mm(x1 - x0), mm(y1 - y0)))
    # Shorten the feed to its ports. Other nets end at the cut, where they would only ring.
    for track in list(board.GetTracks()):
        if track.GetNetname() not in (net, "GND"):
            board.Delete(track)
        elif track.GetNetname() == net and track.Type() != pcbnew.PCB_VIA_T:
            for port in (one, two):
                ends = [track.GetStart(), track.GetEnd()]
                out_of = [beyond((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)), port) for p in ends]
                near = max(
                    abs(pcbnew.ToMM(p.x) - port[0]) + abs(pcbnew.ToMM(p.y) - port[1]) for p in ends
                )
                if all(out_of) and near < 8:
                    board.Delete(track)
                    break
                p = point(*port[:2])
                if any(out_of) and track.HitTest(p):  # the port lies on this piece
                    track.SetStart(p) if out_of[0] else track.SetEnd(p)
        elif not box.Intersects(track.GetBoundingBox()):
            board.Delete(track)
    for part in list(board.GetFootprints()):
        for item in list(part.GraphicalItems()):
            part.Delete(item)
        for pad in list(part.Pads()):
            at = pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y)
            ends = pad.GetNetname() == net and any(beyond(at, p) for p in (one, two))
            other = pad.GetNetname() not in (net, "GND")
            if ends or other or not box.Contains(pad.GetBoundingBox()):
                part.Delete(pad)
        if not list(part.Pads()):
            board.Delete(part)
    # Clip the copper fills as they are, without refilling
    frame = pcbnew.SHAPE_POLY_SET()
    frame.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        frame.Append(mm(x), mm(y))
    for zone in list(board.Zones()):
        if zone.GetIsRuleArea() or zone.GetNetname() != "GND":
            board.Delete(zone)
            continue
        for layer in zone.GetLayerSet().Seq():
            fill = pcbnew.SHAPE_POLY_SET(zone.GetFilledPolysList(layer))
            fill.BooleanIntersection(frame)
            zone.SetFilledPolysList(layer, fill)
    for drawing in list(board.GetDrawings()):
        board.Delete(drawing)
    edge = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT)
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetStart(point(x0, y0))
    edge.SetEnd(point(x1, y1))
    edge.SetWidth(mm(0.02))
    board.Add(edge)
    board.GetDesignSettings().SetAuxOrigin(point(x0, y1))

    fab = out / net / "fab"
    shutil.rmtree(out / net, ignore_errors=True)
    fab.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as folder:
        saved = Path(folder) / "feed.kicad_pcb"
        pcbnew.SaveBoard(str(saved), board)
        # In1 is solid under every feed (layout_rules.py checks it), so nothing below it matters.
        # With the lower planes in, their lossless cavity rings and the run never settles.
        layers = "F.Cu,In1.Cu,Edge.Cuts"
        for command in (
            ["gerbers", "--layers", layers, "--use-drill-file-origin", "--no-protel-ext"],
            ["drill", "--drill-origin", "plot", "--excellon-separate-th", "--excellon-units", "mm"],
        ):
            target = f"{fab}/"
            subprocess.run(
                ["kicad-cli", "pcb", "export", *command, "--output", target, str(saved)],
                check=True, capture_output=True,
            )  # fmt: skip
    write_config(path, net, fab, one, two, (x0, y1))


def write_config(path, net, fab, one, two, origin):
    rows = ["Ref,Val,Package,PosX,PosY,Rot,Side"]
    for i, (x, y, way) in enumerate((one, two), 1):
        place = f"{x - origin[0]:.4f},{origin[1] - y:.4f}"
        rows.append(f"SP{i},Simulation_Port,Simulation_Port,{place},{TURN[way]},top")
    (fab / "feed-top-pos.csv").write_text("\n".join(rows) + "\n")
    layers = [
        {"name": n, "type": t, "color": None, "thickness": h, "material": None, "epsilon": e,
         "lossTangent": loss}
        for n, t, h, e, loss in stackup(path.read_text())
    ]  # fmt: skip
    layers = layers[: next(i for i, layer in enumerate(layers) if layer["name"] == "In1.Cu") + 1]
    (fab / "stackup.json").write_text(json.dumps({"layers": layers, "format_version": "1.0"}))
    port = {"width": 250, "length": 550, "impedance": 50, "layer": 0, "plane": 1}
    config = {
        "format_version": "1.4",
        "frequency": {"start": 1e8, "stop": 6e9},
        "max_steps": 150000,
        "pixel_size": 10,
        "via": {"plating_thickness": 25, "filling_epsilon": 1},
        "grid": {"optimal": 60, "diagonal": 60, "perpendicular": 200, "max": 500},
        "ports": [port | {"excite": True}, port | {"excite": False}],
        "traces": [{"start": 0, "stop": 1, "name": net, "nets": [net]}],
    }
    (fab.parent / "simulation.json").write_text(json.dumps(config, indent=1))


if __name__ == "__main__":
    board_file, target = map(Path, sys.argv[1:])
    for feed in FEEDS:
        crop(board_file, feed, target)
