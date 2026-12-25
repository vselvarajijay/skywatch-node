"""Write everything a board maker needs to build/. Run it with `make export`."""

import shutil
from pathlib import Path

import kicad
from parts import BOARD, BOARD_NAME, HARDWARE_DIR, layout, load_design

BUILD_DIR = Path("build")
COPPER = [name for name, kind, *_ in layout.COPPER_AND_CORE if kind == "copper"]
FAB_LAYERS = ",".join(COPPER) + ",F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts"


def main():
    revision, _ = load_design()
    name = {"radio": "radio-board", "pocket": "pocket-board"}.get(BOARD, "sensor-board")
    package = BUILD_DIR / f"{name}-rev-{revision.lower()}"
    gerbers = package / "gerbers"
    if package.exists():
        shutil.rmtree(package)
    gerbers.mkdir(parents=True)

    schematic = HARDWARE_DIR / f"{BOARD_NAME}.kicad_sch"
    board = HARDWARE_DIR / f"{BOARD_NAME}.kicad_pcb"
    # KiCad treats an output path as a folder only if it ends in a slash.
    folder = f"{gerbers}/"
    kicad.run("pcb", "export", "gerbers", "--layers", FAB_LAYERS, "--output", folder, board)
    kicad.run("pcb", "export", "drill", "--excellon-separate-th", "--output", folder, board)
    kicad.write_bom(schematic, package / "bom.csv")
    kicad.write_placement(board, package / "placement.csv")
    kicad.run("sch", "export", "pdf", "--output", package / "schematic.pdf", schematic)
    for name in ("builder-notes.txt", "rf-review.md"):
        if (HARDWARE_DIR / name).exists():  # only the boards with a radio have a review
            shutil.copy(HARDWARE_DIR / name, package)

    shutil.make_archive(str(package / "gerbers"), "zip", gerbers)
    shutil.make_archive(str(package), "zip", BUILD_DIR, package.name)
    for file in sorted(BUILD_DIR.rglob("*")):
        if file.is_file():
            print(file)


if __name__ == "__main__":
    main()
