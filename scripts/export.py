"""Check KiBot's lists, add ORDER.md and pack the order for PCBWay. `make export` runs this last.

Nothing here contacts a board maker. Any missing part, quantity or part number stops the export.
"""

import csv
import shutil
from pathlib import Path

import kicad
import layout
import order
import pcbnew
from geometry import GND
from parts import BOARD_NAME, HARDWARE_DIR, load_design
from radio_budget import track_impedance

ORDER = Path("build/order")
# PCBWay's regular 4-layer, 1.6 mm stack with 1 oz copper outside and inside, number 1 on
# https://www.pcbway.com/multi-layer-laminated-structure.html, read on 2026-12-25.
PREPREG, PREPREG_PERMITTIVITY = 0.1855, 4.74
CORE = 1.03
RF_TRACK, RF_GAP = 0.30, 0.30
NARROWER = 0.25  # what the antenna tracks need on that stack


def board_facts(parts):
    """What the order form asks for, read from the board file."""
    board = pcbnew.LoadBoard(str(HARDWARE_DIR / f"{BOARD_NAME}.kicad_pcb"))
    tracks = [t for t in board.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
    holes = [t.GetDrillValue() for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    holes += [
        pad.GetDrillSize().x
        for footprint in board.GetFootprints()
        for pad in footprint.Pads()
        if pad.GetDrillSize().x
    ]
    fitted = [part for part in parts.values() if part.assembled]
    on_top = [not board.FindFootprintByReference(part.ref).IsFlipped() for part in fitted]
    smd = [
        bool(board.FindFootprintByReference(part.ref).GetAttributes() & pcbnew.FP_SMD)
        for part in fitted
    ]
    if not all(on_top) or not all(smd):
        raise SystemExit("FAIL ORDER.md is written for surface-mount parts on the top side only")
    narrowest = min(t.GetWidth() for t in tracks) / 1e6
    # The order form counts in mil and its steps are 3, 4, 5, 6 and 8.
    spacing = max(step for step in (3, 4, 5, 6, 8) if step * 0.0254 <= layout.MIN_CLEARANCE)
    if narrowest < spacing * 0.0254:
        raise SystemExit(f"FAIL a {narrowest} mm track is narrower than {spacing} mil")
    rf_nets = {t.GetNetname() for t in tracks if t.GetWidth() == pcbnew.FromMM(RF_TRACK)}
    antennas = {"ANT", "ANT2", "ANT3"}
    if not antennas <= rf_nets - {GND}:
        raise SystemExit("FAIL the antenna tracks are no longer 0.30 mm wide")
    return {
        "width": layout.BOARD_WIDTH,
        "height": layout.BOARD_BOTTOM - layout.BOARD_TOP,
        "layers": board.GetCopperLayerCount(),
        "spacing": spacing,
        "hole": min(holes) / 1e6,
        "smallest_track": narrowest,
        "unique": len({part.mpn for part in fitted}),
        "parts": len(fitted),
        "design_ohm": track_impedance(RF_TRACK, RF_GAP, *layout.COPPER_AND_CORE[1][2:4]),
        "as_drawn_ohm": track_impedance(RF_TRACK, RF_GAP, PREPREG, PREPREG_PERMITTIVITY),
        "narrower_ohm": track_impedance(
            NARROWER, RF_GAP + (RF_TRACK - NARROWER) / 2, PREPREG, PREPREG_PERMITTIVITY
        ),
        "prepreg": PREPREG,
        "permittivity": PREPREG_PERMITTIVITY,
        "core": CORE,
        "rf_track": RF_TRACK,
        "narrower": NARROWER,
    }


def read(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def main():
    revision, parts = load_design()
    name = f"skywatch-receiver-rev-{revision.lower()}-pcbway"
    package = ORDER.parent / name
    # Remove the last package first, so that a failure leaves none.
    Path(f"{package}.zip").unlink(missing_ok=True)
    if package.exists():
        shutil.rmtree(package)

    bom = read(ORDER / "bom.csv")
    placement = order.placement_rows(
        read(ORDER / "kicad-origins.csv"),
        kicad.part_centres(HARDWARE_DIR / f"{BOARD_NAME}.kicad_pcb"),
    )
    problems = order.bom_problems(bom, parts) + order.placement_problems(placement, bom)
    layers = {path.stem.split("-", 1)[1] for path in (ORDER / "gerbers").iterdir()}
    wanted = {f"{side}_{kind}" for side in "FB" for kind in ("Cu", "Mask", "Paste", "Silkscreen")}
    wanted |= {"In1_Cu", "In2_Cu", "Edge_Cuts", "PTH_drill", "NPTH_drill"}
    if layers != wanted:
        problems.append(f"Gerber and drill files differ from what is needed: {layers ^ wanted}")
    renders = [ORDER / f"renders/board-{side}.png" for side in ("top", "bottom")]
    problems += [f"{path} is missing" for path in renders if not path.is_file()]
    if problems:
        raise SystemExit("\n".join(f"FAIL {problem}" for problem in problems))

    package.mkdir()
    shutil.make_archive(str(package / "gerbers"), "zip", ORDER / "gerbers")
    shutil.copy(ORDER / "bom.csv", package)
    shutil.copy(ORDER / "schematic.pdf", package)
    shutil.copytree(ORDER / "renders", package / "renders")
    with (package / "placement.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, order.PLACEMENT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(placement)
    for document in ("builder-notes.txt", "rf-review.md"):
        shutil.copy(HARDWARE_DIR / document, package)
    template = (HARDWARE_DIR / "order-template.md").read_text()
    text = template.format(revision=revision, **board_facts(parts))
    (package / "ORDER.md").write_text(text)
    shutil.make_archive(str(package), "zip", ORDER.parent, name)
    print(f"ok   {len(bom)} BOM lines, {len(placement)} parts, all with a part number")
    print(f"{package}.zip")


if __name__ == "__main__":
    main()
