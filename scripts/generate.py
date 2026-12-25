"""Write the KiCad files from parts.json and layout.py. Run it with `make generate`."""

import csv

from board import write_board
from parts import BOARD_NAME, HARDWARE_DIR, load_design
from schematic import write_library_tables, write_schematic


def write_parts_list(parts, path):
    """The shopping list: one line for each part number."""
    lines = {}
    for ref, part in parts.items():
        if part.assembled:
            lines.setdefault((part.manufacturer, part.mpn), []).append(ref)
    with path.open("w", newline="") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow(
            ("Quantity", "Manufacturer", "Part number", "Value", "LCSC", "Seller", "Places")
        )
        for (manufacturer, mpn), refs in lines.items():
            part = parts[refs[0]]
            seller = part.source or "lcsc.com"
            row = (len(refs), manufacturer, mpn, part.value, part.lcsc, seller, " ".join(refs))
            out.writerow(row)


def generate(revision, parts, directory):
    write_library_tables(parts, directory)
    write_schematic(revision, parts, directory / f"{BOARD_NAME}.kicad_sch")
    write_board(revision, parts, directory / f"{BOARD_NAME}.kicad_pcb")
    write_parts_list(parts, directory / "parts-list.csv")


if __name__ == "__main__":
    generate(*load_design(), HARDWARE_DIR)
