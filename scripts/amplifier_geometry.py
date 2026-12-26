"""Extract the existing top copper and its reference plane, without refilling or saving."""

import json
from hashlib import sha256
from pathlib import Path

import pcbnew
from parts import BOARD_NAME, HARDWARE_DIR
from rail_geometry import outlines, xy

BOARD = HARDWARE_DIR / f"{BOARD_NAME}.kicad_pcb"


def extract(board):
    pads, tracks, vias, planes = [], [], [], {}
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu):
        (ground,) = [
            z
            for z in board.Zones()
            if not z.GetIsRuleArea() and z.GetLayer() == layer and z.GetNetname() == "GND"
        ]
        planes[board.GetLayerName(layer)] = outlines(ground.GetFilledPolysList(layer))
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.FlashLayer(pcbnew.F_Cu):
                key = f"{fp.GetReference()}.{pad.GetNumber()}"
                pads.append(
                    (
                        key,
                        pad.GetNetname(),
                        xy(pad.GetPosition()),
                        outlines(pad.GetEffectivePolygon(pcbnew.F_Cu)),
                    )
                )
    for item in board.GetTracks():
        net = item.GetNetname()
        if isinstance(item, pcbnew.PCB_VIA):
            if item.GetViaType() != pcbnew.VIATYPE_THROUGH:
                raise ValueError("Review via span and drill model")
            vias.append(
                (
                    net,
                    xy(item.GetPosition()),
                    pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)),
                    pcbnew.ToMM(item.GetDrillValue()),
                )
            )
        elif item.GetLayer() == pcbnew.F_Cu:
            if type(item) is not pcbnew.PCB_TRACK:
                raise ValueError("Review nonlinear route")
            tracks.append(
                (net, xy(item.GetStart()), xy(item.GetEnd()), pcbnew.ToMM(item.GetWidth()))
            )
    return dict(
        board_sha256=sha256(BOARD.read_bytes()).hexdigest(),
        pads=pads,
        tracks=tracks,
        vias=vias,
        planes=planes,
    )


if __name__ == "__main__":
    folder = Path("build/electronics")
    folder.mkdir(exist_ok=True, parents=True)
    data = extract(pcbnew.LoadBoard(str(BOARD)))
    (folder / "amplifiers.json").write_text(json.dumps(data))
