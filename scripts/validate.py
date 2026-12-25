"""Check the board design. Run it with `make check-board`.

Every check returns a list of problems. Any problem makes the command fail,
including KiCad warnings, unless ACCEPTED_ERC names it and gives a reason.
"""

import argparse
import re
import tempfile
from pathlib import Path

import kicad
import pcbnew
from compare import describe, differences, net_name
from generate import generate
from parts import BOARD, BOARD_NAME, HARDWARE_DIR, load_design

# Electrical rule findings that are intended. The key is the rule and the pins
# it names. Each entry must match a finding, so a stale entry also fails.
SENSOR_BOARD_ERC = {
    ("pin_to_pin", frozenset({"U1 Pin 5", "#FLG02 Pin 1"})): (
        "SDO is wired to ground to select I2C address 0x76, as the BME280 datasheet "
        "requires. In I2C mode the sensor only reads this pin."
    ),
}
IS_SENSOR_BOARD = BOARD.startswith("rev-")
ACCEPTED_ERC = SENSOR_BOARD_ERC if IS_SENSOR_BOARD else {}

# Raspberry Pi's HAT mechanical drawing puts the header's centre 29 mm along
# from the mounting hole, in line with it, and the hole 3.5 mm from both edges:
# https://github.com/raspberrypi/hats/blob/master/hat-board-mechanical.pdf
# Seen from above, pin 1 is at the end near that hole, in the row away from the
# board edge. These numbers are kept apart from layout.py on purpose.
RASPBERRY_PI_HEADER = {
    "1": (8.37, 4.77),
    "2": (8.37, 2.23),
    "39": (56.63, 4.77),
    "40": (56.63, 2.23),
}
POSITION_TOLERANCE = 0.01

TEST_POINT = "Connector:TestPoint"


def check_electrical_rules(directory):
    problems, seen = [], set()
    for violation in kicad.electrical_violations(directory / f"{BOARD_NAME}.kicad_sch"):
        items = [item["description"] for item in violation["items"]]
        names = (re.match(r"Symbol (\S+ Pin \S+)", item) for item in items)
        key = (violation["type"], frozenset(name[1] for name in names if name))
        if key in ACCEPTED_ERC:
            seen.add(key)
        else:
            problems.append(f"{violation['severity']}: {violation['description']}: {items}")
    problems += [f"accepted finding no longer occurs: {key}" for key in ACCEPTED_ERC.keys() - seen]
    return problems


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


def check_header(board):
    outline = board.GetBoardEdgesBoundingBox()
    # The outline's line is 0.1 mm wide. Its middle is the board edge.
    left = pcbnew.ToMM(outline.GetLeft()) + 0.05
    top = pcbnew.ToMM(outline.GetTop()) + 0.05
    header = board.FindFootprintByReference("J1")
    problems = [] if header.IsFlipped() else ["J1 is not on the bottom"]
    for pin, expected in RASPBERRY_PI_HEADER.items():
        position = header.FindPadByNumber(pin).GetPosition()
        actual = (pcbnew.ToMM(position.x) - left, pcbnew.ToMM(position.y) - top)
        if any(abs(a - e) > POSITION_TOLERANCE for a, e in zip(actual, expected)):
            problems.append(f"J1 pin {pin} is at {actual}, the Raspberry Pi's is at {expected}")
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
        "J1 matches the Raspberry Pi header": lambda: check_header(board),
        "part numbers are present": lambda: check_part_numbers(parts),
        "BOM, placement file and board list the same parts": lambda: check_part_lists(
            parts, directory, board
        ),
        "KiCad files match the generator": lambda: check_files_are_current(
            parts, revision, directory, board
        ),
    }
    if not IS_SENSOR_BOARD:
        del checks["J1 matches the Raspberry Pi header"]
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
    for (rule, pins), reason in ACCEPTED_ERC.items():
        print(f"note accepted electrical finding: {rule}, {' with '.join(sorted(pins))}. {reason}")
    raise SystemExit(any(results.values()))


if __name__ == "__main__":
    main()
