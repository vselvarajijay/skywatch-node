"""S-parameters of the three antenna feeds with gerber2ems and openEMS.

    python3 -m rfaudit.sim_feeds [--check-mesh]

crop_feed.py writes the inputs from the board's own Gerbers. Two meshes must agree.
"""

import argparse
import csv
import json
import math
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .common import AUDIT, Result, digest, judge, load, save
from .run import structure

BANDS = {"ANT": (118, 127.5, 137), "ANT2": (978, 1090), "ANT3": (2402, 2480, 5220, 5745)}
GERBER2EMS = "487f5478ff29cb54a08aacdbd948753000ba0773"
MESH = {"coarse": 70, "fine": 55}  # um across the trace


def solve(folder, pitch):
    """Return {MHz: (S11 dB, S21 dB)}."""
    work = folder / f"mesh{pitch}"
    work.mkdir(exist_ok=True)
    if not (work / "fab").exists():
        (work / "fab").symlink_to("../fab")
    config = json.loads((folder / "simulation.json").read_text())
    config["grid"] |= {"optimal": pitch, "diagonal": pitch}
    (work / "simulation.json").write_text(json.dumps(config))
    # Gerbers carry a creation date, so hash what is drawn and not the comments.
    inputs = {
        f.name: [ln for ln in f.read_text().splitlines() if not re.match(r"%TF|G04|;", ln)]
        for f in sorted((folder / "fab").iterdir()) if f.suffix != ".gbrjob"
    }  # fmt: skip
    key, seen = digest([inputs, config, GERBER2EMS]), work / "inputs.sha256"
    if not seen.exists() or seen.read_text() != key:
        seen.unlink(missing_ok=True)
        run = subprocess.run(["gerber2ems", "-a"], cwd=work, capture_output=True, text=True)
        log = run.stdout + run.stderr
        (work / "run.log").write_text(log)
        if run.returncode or not re.search("end-criteria of .* reached after", log):
            raise RuntimeError(f"{work}: no converged result\n{log[-900:]}")
        seen.write_text(key)
    with (work / "ems/results/Port_0_data.csv").open() as f:
        rows = [[float(v) for v in row] for row in list(csv.reader(f))[1:]]
    return {r[0]: tuple(20 * math.log10(v) for v in r[1:3]) for r in rows}


def at(response, mhz):
    return response[min(response, key=lambda f: abs(f - mhz))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=Path("build/audit"))
    parser.add_argument("--out", type=Path, default=AUDIT / "results/feeds.json")
    args = parser.parse_args()
    limits = load("limits.yaml")
    jobs = [(net, name) for net in BANDS for name in MESH]
    with ThreadPoolExecutor(2) as pool:
        done = pool.map(lambda j: solve(args.work / "feeds" / j[0], MESH[j[1]]), jobs)
        response = dict(zip(jobs, done))
    results, most = [], limits["s_parameters"]["feed_s11_db"]["max"]
    step = limits["solver_quality"]["mesh_change_s21_db"]["max"]
    for net, bands in BANDS.items():
        fine, coarse = response[net, "fine"], response[net, "coarse"]
        worst = max(bands, key=lambda f: at(fine, f)[0])
        s11, s21 = at(fine, worst)
        curve = [[f, *(round(v, 3) for v in at(fine, f))] for f in bands]
        text = f"{net} feed copper: S11 {s11:.1f} dB, S21 {s21:.2f} dB at {worst} MHz"
        margin = most - s11
        results.append(
            Result(f"feeds/s11/{net}", "S-parameters", judge(margin), "SIMULATED", text, margin,
                   data={"mhz_s11_s21": curve})
        )  # fmt: skip
        moved = max(abs(at(fine, f)[1] - at(coarse, f)[1]) for f in bands)
        text = f"{net}: S21 moves {moved:.3f} dB between the two meshes"
        results.append(
            Result(
                f"feeds/mesh/{net}",
                "S-parameters",
                judge(step - moved),
                "SIMULATED",
                text,
                step - moved,
            )
        )
    geometry = json.loads((args.work / "geometry.json").read_text())
    save("feeds", structure(geometry, "feeds"), results)


if __name__ == "__main__":
    main()
