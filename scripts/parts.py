"""Load parts.json, the single source for parts, part numbers and connections."""

import json
from dataclasses import dataclass
from pathlib import Path

BOARD_NAME = "skywatch_receiver"  # the KiCad project's name
HARDWARE_DIR = Path(__file__).resolve().parents[1] / "hardware"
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
