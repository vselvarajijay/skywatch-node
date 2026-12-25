"""Run kicad-cli and read what it writes."""

import csv
import json
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pcbnew

# Columns used by JLCPCB's assembly service, taken from KiCad's own fields.
BOM_FIELDS = "MPN,Reference,Footprint,LCSC,${QUANTITY}"
BOM_LABELS = "Comment,Designator,Footprint,LCSC Part #,Quantity"
PLACEMENT_COLUMNS = ("Designator", "Mid X", "Mid Y", "Layer", "Rotation")


def run(*arguments):
    result = subprocess.run(
        ["kicad-cli", *map(str, arguments)], capture_output=True, text=True, check=False
    )
    if result.returncode:
        raise RuntimeError(f"kicad-cli {' '.join(map(str, arguments))}\n{result.stderr}")


def _run_to_text(suffix, *arguments):
    """Run a command whose last argument is its input file, and return its output file's text."""
    *options, source = arguments
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / f"output{suffix}"
        run(*options, "--output", output, source)
        return output.read_text()


def electrical_violations(schematic):
    options = ("sch", "erc", "--severity-all", "--format", "json")
    report = json.loads(_run_to_text(".json", *options, schematic))
    return [violation for sheet in report["sheets"] for violation in sheet["violations"]]


def design_rule_violations(board):
    options = ("pcb", "drc", "--severity-all", "--schematic-parity", "--format", "json")
    report = json.loads(_run_to_text(".json", *options, board))
    return report["violations"] + report["unconnected_items"] + report["schematic_parity"]


def schematic_pins(schematic):
    """Return {(ref, pin): net}, with None for a pin left unconnected."""
    options = ("sch", "export", "netlist", "--format", "kicadxml")
    root = ET.fromstring(_run_to_text(".xml", *options, schematic))
    pins = {}
    for net in root.iter("net"):
        name = net.get("name")
        for node in net.iter("node"):
            unconnected = name.startswith("unconnected-")
            pins[node.get("ref"), node.get("pin")] = None if unconnected else name
    return pins


def write_bom(schematic, path):
    run(
        *("sch", "export", "bom", "--fields", BOM_FIELDS, "--labels", BOM_LABELS),
        *("--group-by", "MPN,Footprint,LCSC", "--ref-range-delimiter", ""),
        *("--output", path, schematic),
    )


def part_centres(board):
    """Return {ref: (x, y)} for the middle of each part's pads, in millimetres, y upwards.

    KiCad measures the header socket from pin 1, but assemblers expect the middle.
    """
    centres = {}
    for footprint in pcbnew.LoadBoard(str(board)).GetFootprints():
        x, y = zip(*(tuple(pad.GetPosition()) for pad in footprint.Pads()))
        middle = (min(x) + max(x)) / 2, (min(y) + max(y)) / 2
        centres[footprint.GetReference()] = (middle[0] / 1e6, -middle[1] / 1e6)
    return centres


def write_placement(board, path):
    text = _run_to_text(".csv", "pcb", "export", "pos", "--format", "csv", "--units", "mm", board)
    centres = part_centres(board)
    with open(path, "w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(PLACEMENT_COLUMNS)
        for row in csv.DictReader(text.splitlines()):
            x, y = centres[row["Ref"]]
            rotation = float(row["Rot"])
            writer.writerow(
                [row["Ref"], f"{x:.3f}mm", f"{y:.3f}mm", row["Side"].title(), f"{rotation:.1f}"]
            )


def read_rows(path):
    with open(path, newline="") as file:
        return list(csv.DictReader(file))
