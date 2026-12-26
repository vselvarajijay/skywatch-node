"""Extract saved KiCad fill and conductors for isolation_analysis.py. Never refill or save."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import pcbnew
from rail_geometry import outlines, xy


def extract(path):
    board = pcbnew.LoadBoard(str(path))
    layers = board.GetCopperLayerCount()
    if layers not in (4, 6):
        raise ValueError("Check layer references on this stack")
    copper = ["F.Cu", *(f"In{i}.Cu" for i in range(1, layers - 1)), "B.Cu"]
    planes, pads, tracks, vias = [], [], [], []
    for zone in board.Zones():
        if zone.GetIsRuleArea():
            continue
        for layer in copper:
            layer_id = board.GetLayerID(layer)
            if zone.IsOnLayer(layer_id):
                planes.append(
                    (layer, zone.GetNetname(), outlines(zone.GetFilledPolysList(layer_id)))
                )
    for layer in [copper[1], copper[-2]]:
        if not any(ly == layer and net == "GND" and fill for ly, net, fill in planes):
            raise ValueError(f"No saved GND fill on {layer}")
    holes = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                width, height = xy(pad.GetDrillSize())
                if width != height:
                    raise ValueError("Check non-circular NPTH")
                holes.append([xy(pad.GetPosition()), width])
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                if pad.FlashLayer(layer):
                    pads.append(
                        (
                            board.GetLayerName(layer),
                            pad.GetNetname(),
                            f"{fp.GetReference()}.{pad.GetNumber()}",
                            xy(pad.GetPosition()),
                            outlines(pad.GetEffectivePolygon(layer)),
                        )
                    )
    for item in board.GetTracks():
        net = item.GetNetname()
        if isinstance(item, pcbnew.PCB_VIA):
            if item.GetViaType() != pcbnew.VIATYPE_THROUGH:
                raise ValueError("Check via spans")
            vias.append(
                (
                    net,
                    xy(item.GetPosition()),
                    pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)),
                    pcbnew.ToMM(item.GetDrillValue()),
                )
            )
        else:
            if type(item) is not pcbnew.PCB_TRACK:
                raise ValueError("Check curved tracks separately")
            tracks.append(
                (
                    board.GetLayerName(item.GetLayer()),
                    net,
                    xy(item.GetStart()),
                    xy(item.GetEnd()),
                    pcbnew.ToMM(item.GetWidth()),
                )
            )
    bounds = board.GetBoardEdgesBoundingBox()
    return dict(
        board_sha256=sha256(path.read_bytes()).hexdigest(),
        layers=copper,
        holes=sorted(holes),
        bounds=(xy(bounds.GetOrigin()), xy(bounds.GetEnd())),
        pads=pads,
        tracks=sorted(tracks),
        vias=sorted(vias),
        planes=planes,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(json.dumps(extract(args.board), separators=(",", ":")))
