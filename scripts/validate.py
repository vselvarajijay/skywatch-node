"""Check the board design. Run it with `make check-board`.

Every check returns a list of problems. Any problem makes the command fail,
including a KiCad warning.
"""

import argparse
import re
import tempfile
from pathlib import Path

import kicad
import pcbnew
from compare import describe, differences, net_name
from generate import generate
from parts import BOARD_NAME, HARDWARE_DIR, load_design

TEST_POINT = "Connector:TestPoint"


def check_electrical_rules(directory):
    return [
        f"{violation['severity']}: {violation['description']}: "
        f"{[item['description'] for item in violation['items']]}"
        for violation in kicad.electrical_violations(directory / f"{BOARD_NAME}.kicad_sch")
    ]


def check_design_rules(directory):
    return [
        f"{violation['severity']}: {violation['description']}: "
        f"{[item['description'] for item in violation['items']]}"
        for violation in kicad.design_rule_violations(directory / f"{BOARD_NAME}.kicad_pcb")
    ]


def check_pin_nets(parts, schematic, board):
    """Compare every numbered pin in all three sources, in both directions."""
    wanted = {(ref, pin): net for ref, part in parts.items() for pin, net in part.pins.items()}
    problems = []
    for name, found in (("schematic", schematic), ("board", board)):
        for ref, pin in sorted(wanted.keys() | found.keys()):
            expected = wanted.get((ref, pin), "no such pin")
            actual = found.get((ref, pin), "no such pin")
            if expected != actual:
                problems.append(f"{ref} pin {pin}: parts.json {expected}, {name} {actual}")
    return problems


def check_part_numbers(parts):
    problems = []
    for ref, part in parts.items():
        if part.symbol == TEST_POINT:  # bare copper, nothing to buy
            continue
        if not part.mpn:
            problems.append(f"{ref} has no manufacturer number")
        if not re.fullmatch(r"C\d+", part.lcsc) and not part.source:
            problems.append(f"{ref} has no valid LCSC number and no other seller: {part.lcsc!r}")
    return problems


def check_part_lists(parts, directory, board):
    assembled = sorted(ref for ref, part in parts.items() if part.assembled)
    with tempfile.TemporaryDirectory() as temporary:
        bom_file, placement_file = Path(temporary) / "bom.csv", Path(temporary) / "placement.csv"
        kicad.write_bom(directory / f"{BOARD_NAME}.kicad_sch", bom_file)
        kicad.write_placement(directory / f"{BOARD_NAME}.kicad_pcb", placement_file)
        bom = kicad.read_rows(bom_file)
        placement = kicad.read_rows(placement_file)

    problems = []
    bom_refs = [ref for row in bom for ref in row["Designator"].split(",")]
    fitted = [
        footprint.GetReference()
        for footprint in board.GetFootprints()
        if not footprint.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_BOM
    ]
    lists = {
        "BOM": bom_refs,
        "placement file": [row["Designator"] for row in placement],
        "board": fitted,
    }
    for name, refs in lists.items():
        if sorted(refs) != assembled:
            problems.append(f"{name} lists {sorted(refs)}, parts.json lists {assembled}")
    sides = {
        footprint.GetReference(): "Bottom" if footprint.IsFlipped() else "Top"
        for footprint in board.GetFootprints()
    }
    for row in placement:
        if sides.get(row["Designator"]) != row["Layer"]:
            problems.append(f"{row['Designator']}: placement file has it on the wrong side")
    for row in bom:
        for ref in row["Designator"].split(","):
            part = parts.get(ref)
            if part and (row["Comment"], row["LCSC Part #"]) != (part.mpn, part.lcsc):
                problems.append(f"{ref}: BOM part numbers differ from parts.json")
    return problems


def layer_stack(board_file):
    """The part of the file that holds the colours. KiCad's Python cannot read it."""
    return re.search(r"^\t\t\(stackup\n.*?^\t\t\)$", board_file.read_text(), re.M | re.S)[0]


def check_files_are_current(parts, revision, directory, board):
    """The KiCad files must be what `make generate` writes from parts.json and the layout."""
    with tempfile.TemporaryDirectory() as temporary:
        fresh = Path(temporary)
        generate(revision, parts, fresh)
        problems = differences(
            describe(board), describe(pcbnew.LoadBoard(str(fresh / f"{BOARD_NAME}.kicad_pcb")))
        )
        old, new = (
            layer_stack(folder / f"{BOARD_NAME}.kicad_pcb") for folder in (directory, fresh)
        )
        if old != new:
            problems.append("the board's colours or layer stack differ from the generator's output")
        for name in (f"{BOARD_NAME}.kicad_sch", "sym-lib-table", "fp-lib-table"):
            if (fresh / name).read_text() != (directory / name).read_text():
                problems.append(f"{name} differs from the generator's output")
    return problems


def board_pins(board):
    return {
        (footprint.GetReference(), pad.GetNumber()): net_name(pad) or None
        for footprint in board.GetFootprints()
        for pad in footprint.Pads()
        if pad.GetNumber()
    }


def validate(directory, parts_file, only=None):
    """Return {check name: problems}, for every check or only the named ones."""
    revision, parts = load_design(parts_file)
    schematic = kicad.schematic_pins(directory / f"{BOARD_NAME}.kicad_sch")
    board = pcbnew.LoadBoard(str(directory / f"{BOARD_NAME}.kicad_pcb"))
    checks = {
        "KiCad electrical rules": lambda: check_electrical_rules(directory),
        "KiCad design rules": lambda: check_design_rules(directory),
        "pin nets match in parts.json, schematic and board": lambda: check_pin_nets(
            parts, schematic, board_pins(board)
        ),
        "part numbers are present": lambda: check_part_numbers(parts),
        "BOM, placement file and board list the same parts": lambda: check_part_lists(
            parts, directory, board
        ),
        "KiCad files match the generator": lambda: check_files_are_current(
            parts, revision, directory, board
        ),
    }
    return {name: check() for name, check in checks.items() if only is None or name in only}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=HARDWARE_DIR)
    args = parser.parse_args()

    results = validate(args.directory, args.directory / "parts.json")
    for name, problems in results.items():
        print("FAIL" if problems else "ok  ", name)
        for problem in problems:
            print("       ", problem)
    raise SystemExit(any(results.values()))


if __name__ == "__main__":
    main()
