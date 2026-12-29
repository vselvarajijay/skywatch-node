"""Read the saved copper with KiCad's Python and write it as JSON. Changes nothing.

python3 -m rfaudit.geometry board.kicad_pcb geometry.json
"""

import json
import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "scripts")]


def stackup(text):
    """Return [(name, type, thickness, dk, loss)] from the board file, or raise."""
    block = re.search(r"\n\t\t\(stackup\n(.*?)\n\t\t\)", text, re.S)
    if not block:
        raise ValueError("The board file has no stackup. Ask for it, do not guess.")
    layers = []
    for part in re.split(r"\n\t\t\t\(layer ", "\n" + block[1])[1:]:
        name = re.match(r'"([^"]+)"', part)[1]

        def number(key, part=part):
            found = re.search(rf"\({key} ([\d.]+)\)", part)
            return float(found[1]) if found else None

        kind = re.search(r'\(type "([^"]+)"\)', part)[1]
        layers.append(
            (name, kind, number("thickness"), number("epsilon_r"), number("loss_tangent"))
        )
    return layers


def extract(path):
    import pcbnew
    from isolation_extract import extract as copper
    from rail_geometry import outlines, xy

    data = copper(path)
    board = pcbnew.LoadBoard(str(path))
    data["stackup"] = stackup(path.read_text())
    data["parts"] = {
        fp.GetReference(): [*xy(fp.GetPosition()), fp.GetOrientationDegrees(), fp.GetValue()]
        for fp in board.GetFootprints()
    }
    data["rule_areas"] = [
        [
            [board.GetLayerName(layer) for layer in zone.GetLayerSet().Seq()],
            outlines(zone.Outline())[0],
        ]
        for zone in [*board.Zones(), *(z for fp in board.GetFootprints() for z in fp.Zones())]
        if zone.GetIsRuleArea()
    ]
    return data


if __name__ == "__main__":
    source, target = map(Path, sys.argv[1:])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(extract(source), separators=(",", ":")))
