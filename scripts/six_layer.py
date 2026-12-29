"""Build a separate frozen-circuit six-layer layout trial. Never writes to hardware/."""

import argparse
import json
import math
import shutil
from collections import defaultdict
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import amplifier_geometry
import kicad
import layout
import pcbnew
import rail_geometry
import rf_layout
from board import write_board
from compare import describe
from geometry import GND, Track
from parts import BOARD_NAME, HARDWARE_DIR, load_design
from validate import board_pins, check_pin_nets

OUT = Path("build/six-layer")
PROJECT = OUT / "hardware"
# PCBWay regular six-layer #1. Verify the press, plating, mask and residual copper before release.
LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu")
PRESS = (
    ("prepreg", 0.1195, 4.45),
    ("core", 0.430, 4.6),
    ("prepreg", 0.175, 4.74),
    ("core", 0.430, 4.6),
    ("prepreg", 0.1195, 4.45),
)
STACK = tuple(
    row
    for i, layer in enumerate(LAYERS)
    for row in ([("dielectric " + str(i), *PRESS[i - 1])] if i else [])
    + [(layer, "copper", 0.035, None)]
)
RF = frozenset(
    """
IF1 ATT_IN ATT_OUT ATT_THRU ATT_IF XF_50 IFA_IN IFA_OUT IFA_PAD IF2
ANT ANT2 ANT2_LPF ANT3 BPF1_MID BPF1_OUT LNA_IN LNA_OUT BPF2_IN BPF2_MID BPF2_OUT
MIX_RF MIX_RF_LC HPF_MID AMP_IN AMP_OUT SPLIT_IN SPLIT_A SAW_A ADSB_RF
SPLIT_B SAW_B UAT_RF CLK_LO LO_A LO_B LO_IN
""".split()
)
USB = {"USB_DM_C", "USB_DP_C", "USB_DM", "USB_DP"}
RF_WIDTH = 0.186
USB_WIDTH = 0.197

# Existing through vias carry power. Move long rail connections off both outer faces.
# Each rail gets one inner layer and a separate uninterrupted reference on the adjacent outer side.
POWER = (
    (
        "In2.Cu",
        "+3V3",
        (
            (6.3, 0.8),
            (17.0, 0.8),
            (20.8, 4.6),
            (20.8, 20.6),
            (26.6, 26.4),
            (26.6, 43.5),
            (29.6, 46.5),
            (29.6, 79.35),
            (16.5, 79.35),
            (16.5, 61.5),
            (15.6, 60.6),
            (6.5, 60.6),
            (6.5, 53.8),
            (1, 53.8),
            (1, 50),
            (11, 50),
            (11, 48),
            (13, 46),
            (17.2, 46),
            (17.2, 26.5),
            (15.3, 24.6),
            (9.6, 24.6),
            (9.6, 7.4),
            (6.3, 7.4),
        ),
    ),
    (
        "In3.Cu",
        "+5V",
        (
            (3.2, 37.2),
            (7, 37.2),
            (7, 42),
            (11.8, 46.8),
            (15.5, 46.8),
            (15.5, 51.7),
            (16.8, 53),
            (56.6, 53),
            (59, 50.6),
            (59, 45.3),
            (62.6, 45.3),
            (62.6, 56),
            (58, 60.6),
            (58, 69.4),
            (54.6, 69.4),
            (54.6, 66.8),
            (50.5, 66.8),
            (50.5, 60),
            (49, 58.5),
            (10, 58.5),
            (8.5, 57),
            (8.5, 47.5),
            (3.2, 42.2),
        ),
    ),
    *(area for area in layout.POWER_AREAS if area[0] == "F.Cu"),
)
# Retire only the two former inter-zone bridges, now on continuous internal copper.
BRIDGES = {
    *(("+3V3", 22.2, y) for y in (47.4, 48.1, 48.8)),
    *(("+3V3", 24.6, y) for y in (60, 60.7)),
    *(("+5V", x, y) for x in (34, 36, 38) for y in (56, 57)),
}
REMOVE_GND = {(5.8, 21.025), (9.4, 22.5)}
LOCAL_GND = (
    (6.15, 20.525),
    (6.15, 21.525),
    (9.15, 22.275),
    (9.15, 23.275),
    (27.2, -0.75),
    (9.1, 12),
    *((1, y) for y in range(-1, 21, 2)),
    *((63, y) for y in range(-1, 16, 2)),
    *((1, y) for y in range(29, 45, 2)),
    (1, 24.5),
    (6, -6),
    (17, -6),
    (19.5, -6),
    (25.6, -6),
    (37, -6),
    (39, -6),
    (41, -6),
    (43, -6),
    (46, -6),
    (57.8, -6),
    (32, 80),
    (34, 80),
    (14.7, 64.3),
    (13.1, 63.4),
    (14.8, 55.3),
    (16.3, 66.3),
    (18.6, 55.3),
    (22.2, 60),
    (18.1, 61.3),
)
# Explicit through ties selected in clear areas on both faces, away from lands.
# The U40 antenna is beyond the south edge. No perimeter ties may extend past it.
STITCH = (
    (1.0, 49.4),
    (1.0, 56.8),
    (1, 61.6),
    (4.0, 58.2),
    (4.1, 74.7),
    (5.0, 42.6),
    (5.0, 49.8),
    (5.0, 72.4),
    (5.2, 54.0),
    (5.8, 71.3),
    (7.0, 69.8),
    (7.4, 45.4),
    (7.6, 56.8),
    (9.2, 18.4),
    (9.4, 66.6),
    (9.8, 42.0),
    (10.8, 63.1),
    (12.4, 20.6),
    (13.4, 3.2),
    (14.2, 8.6),
    (14.6, 17.6),
    (14.8, 38.2),
    (15.0, 13.0),
    (15.6, 22.4),
    (15.8, 70.4),
    (16.2, 0.8),
    (17.2, 74.2),
    (17.8, 4.2),
    (18.2, 26.4),
    (18.8, 16.0),
    (19.4, 22.6),
    (20.2, 79.4),
    (20.4, 36.2),
    (21.0, 43.4),
    (21.2, 19.4),
    (21.2, 51.8),
    (22.0, 15.0),
    (22.2, 55.6),
    (22.6, 68.2),
    (22.8, 24.0),
    (23.0, 79.4),
    (23.4, 5.0),
    (24.0, 64.0),
    (24.4, 50.4),
    (25.2, 53.8),
    (25.2, 57.6),
    (25.6, 18.6),
    (25.6, 73.4),
    (26.0, 79.4),
    (26.2, 35.2),
    (26.2, 66.8),
    (26.8, 8.2),
    (26.8, 13.6),
    (27.0, 4.2),
    (27.2, 43.4),
    (28.0, 76.2),
    (28.2, 50.6),
    (29.0, 79.4),
    (29.2, 64.6),
    (29.8, 54.4),
    (30.4, 9.6),
    (30.8, 36.6),
    (30.8, 40.6),
    (30.8, 47.8),
    (32.0, 44.2),
    (32.6, 51.4),
    (33.2, 76.0),
    (34.0, 38.6),
    (35.2, 42.2),
    (35.4, 45.6),
    (35.8, 56.0),
    (35.8, 70.0),
    (36.0, 36.0),
    (36.0, 49.0),
    (36.8, 52.6),
    (37.6, 74.8),
    (37.8, 0.6),
    (39.2, -2.4),
    (39.8, 54.4),
    (39.8, 70.0),
    (40.8, 58.4),
    (41.8, 75.8),
    (42.0, -0.6),
    (42.0, 16.0),
    (42.2, 72.4),
    (43.8, 50.4),
    (44.6, 53.6),
    (44.8, -2.4),
    (45.0, 69.8),
    (45.4, 62.6),
    (45.4, 73.6),
    (46.2, 0.6),
    (47.0, 76.6),
    (47.6, 49.6),
    (47.8, 39.2),
    (48.4, 72.0),
    (50.2, 69.2),
    (50.2, 75.0),
    (51.0, 63.6),
    (54.2, 72.2),
    (55.0, 62.2),
    (57.4, 41.6),
    (58.4, 0.4),
    (58.8, 66.6),
    (59.2, 73.8),
    (60.0, 69.8),
    (62.0, 28.6),
    (62.1, 23.4),
    (62.1, 32.9),
    (62.2, 21.4),
    (63, 17.3),
    (63.0, 62.0),
    (63.0, 65.0),
    (63.0, 68.0),
    (63.0, 79.6),
)
TIES = (
    ((7, 21.025), (6.65, 21.025), (6.15, 20.525)),
    ((6.65, 21.025), (6.15, 21.525)),
    ((8.30, 22.775), (8.65, 22.775), (9.15, 22.275)),
    ((8.65, 22.775), (9.15, 23.275)),
    ((27.2, -1.50), (27.2, -0.75)),
)


def routes():
    for track in layout.TRACKS:
        if track.net == GND and any(p in REMOVE_GND for p in track.points):
            continue
        if track.net == "+5V" and track.bottom and track.points[0] == (51.6, 65.6):
            continue
        if track.net == "ANT3":
            track = replace(
                track,
                points=(
                    (32, -4.9),
                    (32, -2.8),
                    (31.4, -2.2),
                    (26.2, -2.2),
                    (24.4, -4),
                    (24.05, -4),
                ),
            )
        if track.net in RF:
            track = replace(track, width=RF_WIDTH)
        elif track.net in USB:
            track = replace(track, width=USB_WIDTH)
        elif track.net == "I2S_BCLK" and track.bottom and track.points[0] == (57.35, 47.34):
            track = replace(
                track,
                points=(
                    (57.35, 47.34),
                    (59.1, 49.09),
                    (59.1, 55.7),
                    (56.2, 58.6),
                    (47.9, 58.6),
                    (47.7, 58.4),
                ),
            )
        elif track.net == "I2S_FS" and track.bottom and track.points[0] == (59.8, 46.515):
            track = replace(
                track,
                points=(
                    (59.8, 46.515),
                    (60.65, 47.365),
                    (60.65, 56),
                    (56.97, 59.68),
                    (50.54, 59.68),
                    (50.3, 59.92),
                    (43.1, 59.92),
                ),
            )
        elif track.net == GND and track.points[-1] == (54.8, 60.14):
            track = replace(track, points=((54.8, 59.74), (54.8, 60.45)))
        elif track.net == "CLK_32K" and track.bottom:
            track = replace(track, points=track.points[:-2] + ((48.11, 57.81), (50.95, 57.81)))
        elif track.net == "CLK_32K" and track.points[0] == (50.55, 58):
            track = replace(track, points=((50.95, 57.81), (52.49, 59.35), (53.6, 59.35)))
        elif track.net == "C5_BOOT_N" and track.bottom and (7.9, 38.9) in track.points:
            track = replace(
                track,
                points=((8.9, 56.2), (8.9, 39.9), (7.56, 38.56), (7.56, 29.23), (10.88, 25.91)),
            )
        yield track
    for points in TIES:
        yield Track(GND, points, 0.30)


def trial():
    changes = {
        ("CLK_32K", 50.55, 58): ("CLK_32K", 50.95, 57.81),
        (GND, 54.8, 60.14): (GND, 54.8, 60.45),
    }
    vias = tuple(
        changes.get(v, v)
        for v in layout.VIAS
        if v not in BRIDGES and (v[0] != GND or v[1:] not in REMOVE_GND)
    )
    return dict(
        COPPER_AND_CORE=STACK,
        POWER_AREAS=POWER,
        GROUND_AREAS=tuple((layer, layout.GROUND_AREAS[0][1]) for layer in LAYERS),
        TRACKS=tuple(routes()),
        VIAS=vias + tuple((GND, x, y) for x, y in LOCAL_GND + STITCH),
        TITLE="Skywatch Receiver - six-layer engineering trial",
    )


def generate(target, rev, parts):
    PROJECT.mkdir(exist_ok=True, parents=True)
    for name in (
        "fp-lib-table",
        "sym-lib-table",
        "skywatch.kicad_sym",
        BOARD_NAME + ".kicad_sch",
        BOARD_NAME + ".kicad_pro",
    ):
        shutil.copyfile(HARDWARE_DIR / name, PROJECT / name)
    shutil.copytree(
        HARDWARE_DIR / "skywatch.pretty", PROJECT / "skywatch.pretty", dirs_exist_ok=True
    )
    with patch.multiple(layout, **trial()):
        write_board(rev, parts, target)
    board = pcbnew.LoadBoard(str(target))
    # KiCad general thickness excludes soldermask. Keep it consistent with the modeled press.
    board.GetDesignSettings().SetBoardThickness(
        pcbnew.FromMM(round(sum(row[2] for row in STACK), 6))
    )
    pcbnew.SaveBoard(str(target), board)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def net_digest(board):
    rows = sorted((ref, pad, net) for (ref, pad), net in board_pins(board).items())
    return sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def verify_pins(original, board, parts):
    schematic = PROJECT / (BOARD_NAME + ".kicad_sch")
    errors = check_pin_nets(parts, kicad.schematic_pins(schematic), board_pins(board))
    if errors or board_pins(board) != board_pins(original):
        raise ValueError(f"Changed pin assignments {errors[:5]}")
    old, new = describe(original), describe(board)
    for category in ("parts", "pads", "outline", "silkscreen", "holes"):
        if category == "holes":
            for facts in (old, new):
                facts[category] = {k: v for k, v in facts[category].items() if k[0] != "via"}
        if old[category] != new[category]:
            raise ValueError(f"Unexpected changes in {category}")
    for item in board.GetTracks():
        if item.GetNetname() in rf_layout.CRITICAL and not item.IsLocked():
            raise ValueError(f"Unlocked {item.GetNetname()} conductor")
    for name in (BOARD_NAME + ".kicad_sch", BOARD_NAME + ".kicad_pro"):
        if (PROJECT / name).read_bytes() != (HARDWARE_DIR / name).read_bytes():
            raise ValueError(f"Changed rules or schematic in {name}")


def usb_paths(board):
    # Walk each plug orientation independently. The two tees have unequal total
    # tree length. Do not include the unselected branch or resistor body.
    pads = {
        (fp.GetReference() + "." + p.GetNumber()): p.GetPosition()
        for fp in board.GetFootprints()
        for p in fp.Pads()
        if p.GetNetname() in USB
    }

    def pos(pt):
        return (pt.x, pt.y)

    graph = defaultdict(dict)
    for item in board.GetTracks():
        if item.GetNetname() not in USB:
            continue
        if isinstance(item, pcbnew.PCB_VIA) or item.GetLayer() != pcbnew.F_Cu:
            raise ValueError("Review USB transition")
        a, b = pos(item.GetStart()), pos(item.GetEnd())
        graph[a][b] = graph[b][a] = math.dist(a, b) / 1e6

    def endpoint(name):
        # Pad positions and generated track coordinates differ by up to 1 nm per axis.
        point = pos(pads[name])
        matches = [pt for pt in graph if math.dist(pt, point) <= 2]
        if len(matches) != 1:
            raise ValueError(f"Check endpoint at {name}")
        return matches[0]

    def walk(start, stop):
        todo = [(endpoint(start), 0)]
        target = endpoint(stop)
        seen = set()
        while todo:
            node, length = todo.pop()
            if node == target:
                return length
            if node in seen:
                continue
            seen.add(node)
            todo.extend((other, length + delta) for other, delta in graph[node].items())
        raise ValueError(f"Missing centerline from {start} to {stop}")

    result = {}
    for side in ("A", "B"):
        lengths = []
        for pin, first, second, r, u in (("6", "3", "4", "33", "14"), ("7", "1", "6", "34", "13")):
            jack = "J1." + side + pin
            chain = [jack, "U20." + first, "U20." + second, "R" + r + ".1"]
            length = sum(walk(a, b) for a, b in zip(chain, chain[1:]))
            if abs(length - walk(jack, chain[-1])) > 1e-6:
                raise ValueError("ESD pad bypass")
            lengths.append(length + walk("R" + r + ".2", "U40." + u))
        if abs(lengths[0] - lengths[1]) > 0.001:
            raise ValueError("Check USB skew")
        result[side] = [round(x, 6) for x in lengths]
    return result


def check_and_plot(path, folder, layers):
    folder.mkdir(exist_ok=True, parents=True)
    schematic = path.with_suffix(".kicad_sch")
    for tool, opts, source in (
        ("sch", ["erc"], schematic),
        ("pcb", ["drc", "--schematic-parity"], path),
    ):
        output = folder / (opts[0] + ".json")
        kicad.run(tool, *opts, "--severity-all", "--format", "json", "-o", output, source)
        doc = json.loads(output.read_text())
        if tool == "sch":
            errors = [v for sheet in doc["sheets"] for v in sheet["violations"]]
        else:
            errors = doc["violations"] + doc["unconnected_items"] + doc["schematic_parity"]
        if errors:
            raise ValueError(f"{len(errors)} findings in {output}: {errors[:3]}")
    kicad.run(
        "pcb",
        "export",
        "svg",
        "--layers",
        ",".join(layers),
        "--mode-multi",
        "--common-layers",
        "Edge.Cuts",
        "--page-size-mode",
        "2",
        "--exclude-drawing-sheet",
        "--drill-shape-opt",
        "2",
        "--output",
        str(folder) + "/",
        path,
    )
    for name in layers:
        image = folder / (path.stem + "-" + name.replace(".", "_") + ".svg")
        if not image.stat().st_size:
            raise ValueError(f"Missing layer {image}")


def verify(target, parts):
    source = HARDWARE_DIR / target.name
    original, board = (pcbnew.LoadBoard(str(p)) for p in (source, target))
    if board.GetCopperLayerCount() != 6:
        raise ValueError("Expected six layers")
    check_and_plot(source, OUT / "control", ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"))
    check_and_plot(target, OUT / "trial", LAYERS)
    verify_pins(original, board, parts)
    if usb_paths(board) != usb_paths(original):
        raise ValueError("USB paths changed")
    proof = dict(
        control=digest(source),
        trial=digest(target),
        schematic=digest(target.with_suffix(".kicad_sch")),
        rules=digest(target.with_suffix(".kicad_pro")),
        pins=len(board_pins(board)),
        control_net_sha256=net_digest(original),
        trial_net_sha256=net_digest(board),
        usb_mm_dp_dm=usb_paths(board),
        unchanged=[
            "footprints",
            "pad nets and positions",
            "outline",
            "mounting holes",
            "silkscreen",
            "schematic",
            "project rules",
        ],
        findings=dict(erc=0, drc=0, unconnected=0, parity=0),
    )
    with patch.object(amplifier_geometry, "BOARD", target):
        (OUT / "amplifiers.json").write_text(json.dumps(amplifier_geometry.extract(board)))
    for path, pcb, stack, folder in (
        (source, original, layout.COPPER_AND_CORE, "control"),
        (target, board, STACK, "trial"),
    ):
        with patch.object(layout, "COPPER_AND_CORE", stack):
            rail = rail_geometry.extract(pcb)
        rail["board_sha256"] = digest(path)
        (OUT / folder / "rail.json").write_text(json.dumps(rail))
    summary = json.dumps(proof, indent=2)
    (OUT / "proof.json").write_text(summary + "\n")
    print(summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-existing", action="store_true", help="Only inspect the saved trial"
    )
    args = parser.parse_args()
    target = PROJECT / (BOARD_NAME + ".kicad_pcb")
    rev, parts = load_design()
    if not args.check_existing:
        generate(target, rev, parts)
    verify(target, parts)


if __name__ == "__main__":
    main()
