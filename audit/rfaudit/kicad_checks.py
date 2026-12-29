"""Run in KiCad 9.0.9: the project's own checks, the RF rules and the copper extraction.

python3 -m rfaudit.kicad_checks <hardware folder> <output folder>
"""

import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from multiprocessing import get_context
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "scripts")]
import kicad  # noqa: E402
from parts import BOARD_NAME  # noqa: E402
from validate import validate  # noqa: E402

from .geometry import extract  # noqa: E402

CHECKS = {
    "erc": "KiCad electrical rules",
    "drc": "KiCad design rules",
    "parity": "pin nets match in parts.json, schematic and board",
    "part-numbers": "part numbers are present",
    "bom": "BOM, placement file and board list the same parts",
    "generated": "KiCad files match the generator",
}


def rf_rules(hardware):
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "hardware"
        shutil.copytree(hardware, copy)
        rules = Path(__file__).resolve().parents[1] / "rf.kicad_dru"
        shutil.copy(rules, copy / f"{BOARD_NAME}.kicad_dru")
        found = kicad.design_rule_violations(copy / f"{BOARD_NAME}.kicad_pcb")
    return [f"{v['description']}: {[i['description'] for i in v['items']]}" for v in found]


def job(name, hardware):
    """One independent part of the work, in its own process and on its own copy of the project.

    KiCad locks and rewrites the project file next to a board, so jobs must not share one.
    """
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "hardware"
        shutil.copytree(hardware, copy)
        return check(name, copy)


def check(name, hardware):
    if name == "geometry":
        return extract(hardware / f"{BOARD_NAME}.kicad_pcb")
    if name == "rf-rules":
        return {name: rf_rules(hardware)}
    keys = name.split()
    own = validate(hardware, hardware / "parts.json", [CHECKS[k] for k in keys])
    return {k: own[CHECKS[k]] for k in keys}


def main():
    hardware, out = map(Path, sys.argv[1:])
    out.mkdir(parents=True, exist_ok=True)
    (out / "basics.json").unlink(missing_ok=True)  # an old result must not pass for a new one
    jobs = ("geometry", "rf-rules", "drc", "generated", "erc parity part-numbers bom")
    # Fresh processes: a fork would inherit the state KiCad already set up in this one.
    workers = min(len(jobs), os.cpu_count())
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        try:
            data, *parts = pool.map(job, jobs, [hardware] * len(jobs))
        except BrokenProcessPool as crash:
            print(f"A KiCad process crashed: {crash}", file=sys.stderr, flush=True)
            os._exit(139)  # what scripts/retry_crash.sh runs again
    results = {k: v for part in parts for k, v in part.items()}
    if missing := {*CHECKS, "rf-rules"} - results.keys():
        raise SystemExit(f"These checks did not run: {missing}")
    (out / "geometry.json").write_text(json.dumps(data, separators=(",", ":")))
    (out / "basics.json").write_text(
        json.dumps({"board_sha256": data["board_sha256"], "checks": results}, indent=1)
    )


if __name__ == "__main__":
    main()
