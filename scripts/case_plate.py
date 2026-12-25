"""Put both case parts on one plate for a Bambu Lab A1. Run it with `make case-a1`.

Needs Bambu Studio 2.7. Its command line does not follow the links between its own setting files,
so this joins them first.
"""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

STUDIO = Path(os.environ.get("BAMBU_STUDIO", "/Applications/BambuStudio.app/Contents"))
PROFILES = STUDIO / "Resources/profiles/BBL"
CASE = Path(__file__).resolve().parents[1] / "hardware/case"
SETTINGS = {
    "machine": ("Bambu Lab A1 0.4 nozzle", {}),
    "process": ("0.20mm Standard @BBL A1", {"wall_loops": "4", "enable_support": "0"}),
    "filament": ("Generic PETG @BBL A1", {"filament_colour": ["#161616"]}),
}


def profile(kind, name):
    """One of Bambu Studio's settings files, with everything it takes from others."""
    own = json.loads((PROFILES / kind / f"{name}.json").read_text())
    joined = profile(kind, own.pop("inherits")) if own.get("inherits") else {}
    for other in own.pop("include", []):
        extra = profile(kind, other)
        joined |= {k: v for k, v in extra.items() if k.endswith("_gcode")}
    return joined | own


def main():
    with tempfile.TemporaryDirectory() as directory:
        for kind, (name, changes) in SETTINGS.items():
            settings = profile(kind, name) | changes | {"from": "system"}
            (Path(directory) / f"{kind}.json").write_text(json.dumps(settings))
        for part in ("base", "lid"):
            shutil.copy(CASE / f"{part}.stl", directory)
        subprocess.run(
            [
                *(STUDIO / "MacOS/BambuStudio", "--debug", "1"),
                *("--load-settings", "machine.json;process.json"),
                *("--load-filaments", "filament.json"),
                *("--curr-bed-type", "Textured PEI Plate"),
                *("--arrange", "1", "--orient", "0", "--allow-rotations=0"),
                *("--export-3mf", "plate.3mf", "--outputdir", directory),
                *("base.stl", "lid.stl"),
            ],
            cwd=directory,
            check=True,
        )
        shutil.copy(Path(directory) / "plate.3mf", CASE / "skywatch-case-bambu-a1.3mf")


if __name__ == "__main__":
    main()
