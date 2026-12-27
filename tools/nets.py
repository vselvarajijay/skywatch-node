"""Build the review site's net index from the two checked KiCad extractions.

Run from the repository root after make isolation-audit, using the boards named
in proof.json. Coordinates are KiCad millimetres. Track lengths exclude via
barrels and plane fills. Logical pins are unique even for multi-land packages.
"""

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

EVIDENCE = Path("docs/rev-e/six-layer")
EXTRACTS = Path("build/isolation-audit")
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "nets.json"


def read_csv(board, name):
    with (EVIDENCE / board / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def extract(board, proof, pins):
    data = json.loads((EXTRACTS / f"{board}.json").read_bytes())
    pcb = (
        EVIDENCE / board if board == "trial" else Path("hardware")
    ) / "skywatch_receiver.kicad_pcb"
    if not (data["board_sha256"] == proof[board] == hashlib.sha256(pcb.read_bytes()).hexdigest()):
        raise ValueError(f"Stale PCB extraction for {board}")

    rows = read_csv(board, "references.csv")
    categories = {"GND": "Ground", **{r["net"]: r["category"] for r in rows}}
    nets = {
        name: dict(net=name, category=categories[name], pins=[], vias=[], tracks=[], pads=[])
        for name in sorted(categories)
    }
    connected = {(f"{ref}.{pin}", net) for ref, pin, net in pins if net is not None}
    for label, net in sorted(connected):
        nets[net]["pins"].append(label)

    lands = set()
    for layer, net, pin, point, _ in data["pads"]:
        if net.startswith("unconnected-"):
            continue
        lands.add((pin, net))
        nets[net]["pads"].append([layer, *point, pin])
    if lands != connected:
        raise ValueError(f"Pad map differs from parts.json on {board}")

    lengths = defaultdict(float)
    widths = defaultdict(set)
    for layer, net, start, end, width in data["tracks"]:
        nets[net]["tracks"].append([layer, *start, *end, width])
        lengths[layer, net] += math.dist(start, end)
        widths[layer, net].add(width)
    expected = {(r["layer"], r["net"]) for r in rows}
    if {k for k in lengths if k[1] != "GND"} != expected:
        raise ValueError(f"Trace inventory differs on {board}")
    for r in rows:
        key = r["layer"], r["net"]
        if abs(lengths[key] - float(r["length_mm"])) > 1e-6 or widths[key] != set(
            map(float, r["widths_mm"].split())
        ):
            raise ValueError(f"Trace geometry differs on {board} for {key}")

    counts = Counter(r["net"] for r in read_csv(board, "transitions-all.csv"))
    counts["GND"] = int(read_csv(board, "summary.csv")[0]["ground_vias"])
    if len({tuple(pt) for _, pt, *_ in data["vias"]}) != len(data["vias"]):
        raise ValueError(f"Duplicate via positions on {board}")
    for net, point, *_ in data["vias"]:
        nets[net]["vias"].append(point)
    for name, record in nets.items():
        if len(record["vias"]) != counts[name]:
            raise ValueError(f"Via count differs on {board} for {name}")
        for field in ("tracks", "vias", "pads"):
            record[field].sort()
    return list(nets.values())


def main():
    proof = json.loads((EVIDENCE / "proof.json").read_bytes())
    parts = json.loads(Path("hardware/parts.json").read_bytes())["parts"]
    pins = sorted(
        (ref, pin, net) for ref, part in parts.items() for pin, net in part["pins"].items()
    )
    digest = hashlib.sha256(json.dumps(pins, separators=(",", ":")).encode()).hexdigest()
    if len(pins) != proof["pins"] or not (
        proof["control_net_sha256"] == proof["trial_net_sha256"] == digest
    ):
        raise ValueError("Logical net map differs from the reviewed boards")
    payload = {board: extract(board, proof, pins) for board in ("trial", "control")}
    if [r["pads"] for r in payload["trial"]] != [r["pads"] for r in payload["control"]]:
        raise ValueError("Expected identical pad placement")
    OUTPUT.parent.mkdir(exist_ok=True, parents=True)
    OUTPUT.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False) + "\n")
    for board, nets in payload.items():
        print(
            board,
            len(nets),
            {k: sum(len(r[k]) for r in nets) for k in ("pins", "pads", "tracks", "vias")},
        )


if __name__ == "__main__":
    main()
