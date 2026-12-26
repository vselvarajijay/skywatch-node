"""Render the documentation views of the routed board with KiCad's Python."""

import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

import layout
import pcbnew
from parts import BOARD_NAME, HARDWARE_DIR
from PIL import Image

# All four panels look through the board from above, so vias line up.
PANELS = {
    pcbnew.F_Cu: (6, 31, "Top"),
    pcbnew.B_Cu: (76, 31, "Bottom"),
    pcbnew.In1_Cu: (6, 132, "Inner 1"),
    pcbnew.In2_Cu: (76, 132, "Inner 2"),
}
COLORS = {
    "Other nets": "#ffd077",
    "+3V3": "#49e1c1",
    "+5V": "#ff826a",
    "GND": "#739bb3",
    "Unused pins": "#9d8aa9",
}
STYLE = """
text { font: 2.1px Arial, sans-serif; fill: #c7d7e3 }
.heading { font-size: 3.6px; font-weight: bold; fill: white }
.layer { font-size: 2.6px; font-weight: bold; fill: white }
.zone { opacity: .72 }
.ground .zone { opacity: .37 }
.net { cursor: pointer; outline: none }
.net:not(.ground):hover, .net:focus { color: white }
.net:focus .zone { opacity: .85 }
#nets:focus-within + .hint { display: none }
.net:focus .detail { display: block; fill: white }
#nets:focus-within .net:not(:focus) { opacity: .23 }
"""


def point(position):
    return f"{position.x / 1e6:g},{position.y / 1e6:g}"


def path(polygons):
    """Use KiCad's actual copper contours, including cutouts in the pours."""
    outlines = []
    for i in range(polygons.OutlineCount()):
        rings = [polygons.COutline(i)]
        rings.extend(polygons.CHole(i, j) for j in range(polygons.HoleCount(i)))
        for ring in rings:
            points = (point(ring.CPoint(j)) for j in range(ring.PointCount()))
            outlines.append("M" + " ".join(points) + "Z")
    return "".join(outlines)


def circle(parent, item, diameter):
    x, y = item.GetPosition()
    ET.SubElement(parent, "circle", cx=f"{x / 1e6:g}", cy=f"{y / 1e6:g}", r=f"{diameter / 2e6:g}")


def on_layer(parent, layer):
    x, y, _ = PANELS[layer]
    left, top = layout.SHEET_ORIGIN
    return ET.SubElement(
        parent, "g", transform=f"translate({x - left} {y - top - layout.BOARD_TOP})"
    )


def draw_panels(board):
    """Draw the board outline, headings and key at the same scale for each layer."""
    svg = ET.Element(
        "svg",
        xmlns="http://www.w3.org/2000/svg",
        viewBox="0 0 146 226",
        width="1168",
        height="1808",
    )
    ET.SubElement(svg, "title").text = "Skywatch receiver copper layers"
    ET.SubElement(svg, "style").text = STYLE
    ET.SubElement(svg, "rect", width="146", height="226", fill="#101d2b")
    ET.SubElement(
        svg, "text", {"class": "heading"}, x="6", y="9"
    ).text = "Skywatch  /  Copper layers"
    rev = board.GetTitleBlock().GetRevision()
    ET.SubElement(
        svg, "text", {"text-anchor": "end"}, x="140", y="9"
    ).text = f"Rev {rev}    /    All layers viewed from above"
    for x, (name, color) in zip((6, 29, 46, 61, 77), COLORS.items(), strict=True):
        ET.SubElement(svg, "circle", cx=str(x + 1), cy="15", r="1", fill=color)
        ET.SubElement(svg, "text", x=str(x + 3), y="15.7").text = name

    outline = pcbnew.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(outline):
        raise ValueError("Cannot draw the board outline")
    for layer, (x, y, label) in PANELS.items():
        ET.SubElement(svg, "text", {"class": "layer"}, x=str(x), y=str(y - 2)).text = label
        ET.SubElement(
            svg, "text", {"text-anchor": "end"}, x=str(x + layout.BOARD_WIDTH), y=str(y - 2)
        ).text = board.GetLayerName(layer)
        ET.SubElement(on_layer(svg, layer), "path", d=path(outline), fill="#06101c")
    return svg


def copper_map(board):
    """Group all copper for each net so one click highlights it across layers."""
    svg = draw_panels(board)
    nets = ET.SubElement(svg, "g", id="nets", fill="currentColor")
    ET.SubElement(
        svg, "text", {"class": "hint"}, x="6", y="21"
    ).text = "In a browser, select a pad, track or via to follow its net. Click outside to clear."
    holes = ET.SubElement(svg, "g", {"pointer-events": "none"}, fill="#02070e")
    drills = {layer: on_layer(holes, layer) for layer in PANELS}
    groups, layers = {}, {}
    pins = defaultdict(set)

    def group(item, layer):
        net = item.GetNetname()
        if net not in groups:
            key = "Unused pins" if net.startswith("unconnected-") else net
            color = COLORS.get(key, COLORS["Other nets"])
            kind = "net ground" if net == "GND" else "net"
            groups[net] = ET.SubElement(nets, "g", {"class": kind}, tabindex="0", color=color)
        if (net, layer) not in layers:
            layers[net, layer] = on_layer(groups[net], layer)
        return layers[net, layer]

    for zone in board.Zones():
        if zone.GetIsRuleArea():
            continue
        layer = zone.GetLayer()
        shape = path(zone.GetFilledPolysList(layer))
        ET.SubElement(
            group(zone, layer), "path", {"class": "zone", "fill-rule": "evenodd"}, d=shape
        )
    for track in board.GetTracks():
        if isinstance(track, pcbnew.PCB_VIA):
            for layer in PANELS:
                if track.FlashLayer(layer):
                    circle(group(track, layer), track, track.GetWidth(layer))
                circle(drills[layer], track, track.GetDrillValue())
        else:
            line = f"M{point(track.GetStart())}L{point(track.GetEnd())}"
            style = {"stroke-width": f"{track.GetWidth() / 1e6:g}", "stroke-linecap": "round"}
            ET.SubElement(
                group(track, track.GetLayer()), "path", style, d=line, stroke="currentColor"
            )
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            hole = pcbnew.SHAPE_POLY_SET()
            if pad.TransformHoleToPolygon(hole, 0, pcbnew.FromMM(0.005)):
                for layer in PANELS:
                    ET.SubElement(drills[layer], "path", d=path(hole))
            if not pad.GetNumber():
                continue
            pin = f"{footprint.GetReference()}.{pad.GetNumber()}"
            name = pad.GetNetname()
            pins[name].add(pin)
            label = "Unused" if name.startswith("unconnected-") else name
            for layer in PANELS:
                if pad.FlashLayer(layer):
                    shape = path(pad.GetEffectivePolygon(layer))
                    pad_path = ET.SubElement(group(pad, layer), "path", d=shape)
                    ET.SubElement(pad_path, "title").text = f"{pin} · {label}"

    for name, net in groups.items():
        label = "Unused pin" if name.startswith("unconnected-") else name
        ends = " · ".join(sorted(pins[name]))
        if len(ends) > 82:
            ends = f"{len(pins[name])} pins"
        summary = f"{label}    /    {ends}"
        net.insert(0, ET.Element("title"))
        net[0].text = summary
        ET.SubElement(
            net, "text", {"class": "detail"}, display="none", x="6", y="21"
        ).text = summary
    ET.indent(svg)
    return ET.ElementTree(svg)


def reveal_tracks(board):
    """Highlight a via ring only where a visible track meets it."""
    connections = board.GetConnectivity()
    open_mask = pcbnew.TENTING_MODE_NOT_TENTED
    covered = pcbnew.TENTING_MODE_TENTED
    for track in board.GetTracks():
        if isinstance(track, pcbnew.PCB_VIA):
            layers = {t.GetLayer() for t in connections.GetConnectedTracks(track)}
            track.SetFrontTentingMode(open_mask if pcbnew.F_Cu in layers else covered)
            track.SetBackTentingMode(open_mask if pcbnew.B_Cu in layers else covered)
        else:
            track.SetHasSolderMask(True)


def render(images):
    board = pcbnew.LoadBoard(str(HARDWARE_DIR / f"{BOARD_NAME}.kicad_pcb"))
    images.mkdir(exist_ok=True, parents=True)
    copper_map(board).write(images / "board-copper.svg", encoding="utf-8")
    # Open the mask over actual tracks and via rings only on a disposable copy.
    # Neither the source PCB nor the order package should have these openings.
    with tempfile.TemporaryDirectory() as work:
        preview = Path(work) / "preview.kicad_pcb"
        reveal_tracks(board)
        pcbnew.SaveBoard(str(preview), board)
        subprocess.run(["scripts/render_board.sh", work, preview], check=True)
        # Supersample the thin diagonal tracks and small via rings.
        for side in ("top", "bottom"):
            name = f"board-{side}.png"
            with Image.open(Path(work) / name) as frame:
                frame.resize((1440, 1800), Image.Resampling.LANCZOS).save(images / name)


if __name__ == "__main__":
    render(Path(sys.argv[1]))
