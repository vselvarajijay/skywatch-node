"""Paths, inputs, results and waivers shared by every check."""

import ast
import json
from dataclasses import asdict, dataclass, field
from datetime import date
from hashlib import sha256
from math import log10
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "audit"
BOARD = ROOT / "hardware/skywatch_receiver.kicad_pcb"

# What each cached result comes from, besides the board. A change makes the result STALE.
# "model" results also read the model and the coupling that was simulated before them.
MADE_BY = {
    "coupling": ("sim_antennas", "antenna_model", "mom", "fem"),
    "noise": ("sim_noise", "antenna_model", "mom"),
    "feeds": ("sim_feeds", "crop_feed"),
    "circuits": ("sim_circuits",),
    "extraction": ("sim_extraction",),
    "thermal": ("sim_thermal",),
    "thermal_fine": ("sim_thermal",),
    "critical": ("sim_critical", "fdtd"),
    "radio": ("sim_radio", "coexist"),
    "sweeps": ("sim_sweeps", "coexist"),
    "solvers": ("solvers", "fdtd", "mom", "sim_noise"),
}
USES_MODEL = ("radio", "sweeps")

# FAIL breaks a limit whatever the unknown inputs turn out to be, or uses none.
# UNPROVEN breaks it with the conservative assumption and meets it with the best case.
# ASSUMED meets it with the conservative assumption. It is not a clean pass.
# STALE used simulation results of another layout. NOT RUN had no result to judge.
STATUSES = ("FAIL", "STALE", "NOT RUN", "UNPROVEN", "ASSUMED", "INFO", "PASS")
BLOCKS = {"FAIL", "STALE", "NOT RUN", "UNPROVEN"}
LABELS = ("MEASURED FROM LAYOUT", "SIMULATED", "CALCULATED", "ASSUMED")


@dataclass
class Result:
    id: str
    group: str
    status: str
    label: str
    summary: str
    margin: float | None = None  # positive meets the limit, in `unit`
    unit: str = "dB"
    data: dict = field(default_factory=dict)
    assumptions: list = field(default_factory=list)
    waived: str = ""

    def __post_init__(self):
        if self.status not in STATUSES or self.label not in LABELS:
            raise ValueError(f"{self.id}: {self.status} / {self.label}")
        if self.margin is not None:
            self.margin = round(float(self.margin), 3)


def judge(margin, best=None, assumed=False):
    """`best` is the margin with every unknown at its most favorable plausible value."""
    if margin >= 0:
        return "ASSUMED" if assumed else "PASS"
    return "UNPROVEN" if assumed and best is not None and best >= 0 else "FAIL"


def load(name):
    return yaml.safe_load((AUDIT / name).read_text())


def apply_waivers(results, waivers, today=None):
    """Mark waived failures. A waiver without all its fields, or past its date, is an error."""
    today = today or date.today()
    problems, used = [], set()
    by_id = {r.id: r for r in results}
    for w in waivers or []:
        missing = [k for k in ("id", "reason", "owner", "expires") if not w.get(k)]
        if missing:
            problems.append(f"waiver {w.get('id')}: missing {', '.join(missing)}")
            continue
        if w["expires"] < today:
            problems.append(f"waiver {w['id']} expired on {w['expires']}")
            continue
        used.add(w["id"])
        if w["id"] not in by_id:
            problems.append(f"waiver {w['id']} matches no check")
        elif by_id[w["id"]].status in ("STALE", "NOT RUN"):
            problems.append(f"waiver {w['id']}: a {by_id[w['id']].status} result cannot be waived")
        else:
            by_id[w["id"]].waived = f"{w['reason']} ({w['owner']}, until {w['expires']})"
    return problems


def digest(value):
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def dump(results):
    return [asdict(r) for r in results]


def method(name):
    """Hash of the code, solver versions and limits behind a cached result.

    Formatting and comments in the Python code don't count.
    """
    parts = [
        ast.dump(ast.parse((AUDIT / f"rfaudit/{module}.py").read_text()))
        for module in MADE_BY[name]
    ]
    parts.append(load("limits.yaml"))
    parts += [(AUDIT / f).read_text() for f in ("Dockerfile", "requirements.txt")]
    if name in USES_MODEL:
        parts.append(load("model.yaml"))
        for other in ("coupling", "noise"):
            path = AUDIT / f"results/{other}.json"
            parts.append(path.read_text() if path.exists() else None)
    return digest(parts)


def save(name, structure, results, **more):
    """Write audit/results/<name>.json with the hashes that say what it is valid for."""
    out = {"structure": structure, "method": method(name), **more, "results": dump(results)}
    path = AUDIT / f"results/{name}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=1, default=float) + "\n")
    for r in results:
        print(r.status, r.margin, r.unit, r.summary)


def db(x):
    return 10 * log10(x)


def undb(x):
    return 10 ** (x / 10)
