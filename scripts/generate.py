"""Write the KiCad files from parts.json and layout.py. Run it with `make generate`."""

from board import write_board
from parts import BOARD_NAME, HARDWARE_DIR, load_design
from schematic import write_library_tables, write_schematic


def generate(revision, parts, directory):
    write_library_tables(parts, directory)
    write_schematic(revision, parts, directory / f"{BOARD_NAME}.kicad_sch")
    write_board(revision, parts, directory / f"{BOARD_NAME}.kicad_pcb")


if __name__ == "__main__":
    generate(*load_design(), HARDWARE_DIR)
