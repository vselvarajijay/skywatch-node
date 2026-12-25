"""Write the KiCad schematic and board. Run it with `make generate`."""

import argparse
from pathlib import Path

from board import write_board
from parts import BOARD_NAME, HARDWARE_DIR, PARTS_FILE, load_design
from schematic import write_schematic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parts", type=Path, default=PARTS_FILE)
    parser.add_argument("--output", type=Path, default=HARDWARE_DIR)
    args = parser.parse_args()

    revision, parts = load_design(args.parts)
    args.output.mkdir(parents=True, exist_ok=True)
    write_schematic(revision, parts, args.output / f"{BOARD_NAME}.kicad_sch")
    write_board(revision, parts, args.output / f"{BOARD_NAME}.kicad_pcb")


if __name__ == "__main__":
    main()
