"""Extract the actual +3V3 copper and two alternative fills using KiCad in a temp directory."""

import json
import shutil
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import kicad
import layout
import pcbnew
from board import write_board
from compare import describe
from parts import BOARD_NAME, HARDWARE_DIR, load_design
from validate import layer_stack

OUTPUT = Path("build/rails")
RAIL = "+3V3"

# Board coordinates relative to the 100,100 mm drawing origin. The U40 antenna begins at y=81.
SOUTH = ((1, 50), (8.4, 50), (8.4, 59.6), (29, 59.6))
CUTS = {
    "control": ((29, 80), (1, 80)),
    "wide": ((29, 79.35), (15, 79.35), (15, 64), (1, 64)),
    "edge": ((29, 79.35), (14.4, 79.35), (14.4, 74.65), (1.65, 74.65), (1.65, 61), (1, 61)),
}


def xy(pt):
    return tuple(pcbnew.ToMM(v) for v in pt)


def outlines(poly):
    return [
        [xy(outline.CPoint(i)) for i in range(outline.PointCount())]
        for outline in (poly.COutline(j) for j in range(poly.OutlineCount()))
    ]


def extract(board):
    pads, tracks, vias, zones = {}, [], [], []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() == RAIL:
                key = f"{fp.GetReference()}.{pad.GetNumber()}"
                if not pad.FlashLayer(pcbnew.F_Cu) or pad.GetDrillSize().x or key in pads:
                    raise ValueError(f"Unexpected pad type or number at {key}")
                pads[key] = outlines(pad.GetEffectivePolygon(pcbnew.F_Cu))

    for t in board.GetTracks():
        net = t.GetNetname()
        if isinstance(t, pcbnew.PCB_VIA):
            if net == RAIL:
                if t.GetViaType() != pcbnew.VIATYPE_THROUGH:
                    raise ValueError("Review barrel model")
                vias.append(
                    (
                        xy(t.GetPosition()),
                        pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)),
                        pcbnew.ToMM(t.GetDrillValue()),
                    )
                )
        elif net == RAIL or t.GetLayer() == pcbnew.B_Cu:
            if type(t) is not pcbnew.PCB_TRACK:
                raise ValueError("Review track geometry")
            tracks.append(
                (
                    net,
                    board.GetLayerName(t.GetLayer()),
                    xy(t.GetStart()),
                    xy(t.GetEnd()),
                    pcbnew.ToMM(t.GetWidth()),
                )
            )
    for z in board.Zones():
        layer = z.GetLayer()
        if z.GetNetname() == RAIL or layer == pcbnew.In2_Cu:
            zones.append(
                (z.GetNetname(), board.GetLayerName(layer), outlines(z.GetFilledPolysList(layer)))
            )
    return dict(
        pads=pads,
        tracks=sorted(tracks),
        vias=sorted(vias),
        zones=zones,
        stack=layout.COPPER_AND_CORE,
    )


def zone_key(points):
    return RAIL, "In2.Cu", tuple((100 + x, 100 + y) for x, y in points)


def study():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    original = HARDWARE_DIR / f"{BOARD_NAME}.kicad_pcb"
    old = describe(pcbnew.LoadBoard(str(original)))
    current = SOUTH + CUTS["edge"]
    zone = ("In2.Cu", RAIL, current)
    if layout.POWER_AREAS.count(zone) != 1:
        raise ValueError("Update the comparison to match the board")
    with TemporaryDirectory() as tmp:
        project = Path(tmp) / "hardware"
        shutil.copytree(HARDWARE_DIR, project)
        board_path = project / original.name
        for name, outline in CUTS.items():
            expected = {kind: facts.copy() for kind, facts in old.items()}
            if name != "edge":
                # The other two layouts predate the ties in the newly reclaimed strip.
                trial = ("In2.Cu", RAIL, SOUTH + outline)
                zones = tuple(trial if z == zone else z for z in layout.POWER_AREAS)
                vias = tuple(v for v in layout.VIAS if v not in layout.U40_RETURN_VIAS)
                with patch.object(layout, "POWER_AREAS", zones), patch.object(layout, "VIAS", vias):
                    write_board(*load_design(), board_path)
                expected["zones"][zone_key(current)] -= 1
                expected["zones"][zone_key(SOUTH + outline)] += 1
                for net, x, y in layout.U40_RETURN_VIAS:
                    expected["holes"][("via", net, (100 + x, 100 + y), layout.VIA_DRILL)] -= 1
            else:
                shutil.copyfile(original, board_path)
            board = pcbnew.LoadBoard(str(board_path))
            if describe(board) != expected or layer_stack(board_path) != layer_stack(original):
                raise ValueError(f"{name} has unexpected changes")
            failures = kicad.design_rule_violations(board_path)
            if failures:
                raise ValueError(f"{name} failed DRC or parity: {failures[:3]}")
            data = extract(board)
            data["board_sha256"] = sha256(original.read_bytes()).hexdigest()
            (OUTPUT / f"{name}.json").write_text(json.dumps(data))
            print(name, "DRC, parity, structure OK", flush=True)


if __name__ == "__main__":
    study()
