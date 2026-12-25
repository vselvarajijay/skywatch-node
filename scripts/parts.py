"""Load parts.json, the single source for parts, part numbers and connections.

The BOARD environment variable picks the board: "rev-b" (the default), "rev-c", "radio" or
"pocket".
"""

import importlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

# Board: (folder under hardware/, module that says where everything goes, KiCad project name)
BOARDS = {
    "rev-b": ("sensor-board", "layout", "pi_sensor_board"),
    "rev-c": ("sensor-board-rev-c", "layout_rev_c", "pi_sensor_board"),
    "radio": ("radio-board", "layout_radio", "radio_board"),
    "pocket": ("pocket", "layout_pocket", "pocket_board"),
}
BOARD = os.environ.get("BOARD") or "rev-b"
FOLDER, LAYOUT_MODULE, BOARD_NAME = BOARDS[BOARD]
layout = importlib.import_module(LAYOUT_MODULE)

HARDWARE_DIR = Path(__file__).resolve().parents[1] / "hardware" / FOLDER
PARTS_FILE = HARDWARE_DIR / "parts.json"


@dataclass(frozen=True)
class Part:
    ref: str
    symbol: str
    value: str
    footprint: str
    manufacturer: str
    mpn: str
    lcsc: str
    pins: dict  # pin number -> net name, or None for a pin left unconnected
    source: str = ""  # who sells it, when LCSC does not
    fitted: bool = True  # False for a part whose pads are left empty

    @property
    def assembled(self):
        """True for a part the assembler fits. Test points are bare copper with no part number."""
        return self.fitted and bool(self.mpn)


def load_design(path=PARTS_FILE):
    """Return (revision, {ref: Part})."""
    design = json.loads(Path(path).read_text())
    parts = {ref: Part(ref=ref, **fields) for ref, fields in design["parts"].items()}
    return design["revision"], parts
