# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2.0,<3", "scipy>=1.14,<2", "shapely>=2.1,<3", "pillow>=11,<13", "pyyaml>=6,<7"]
# ///
"""Build the main page's data, layer drawings, images and review package from the current board.

Every number comes from the KiCad files or from the audit. Run it from the repository root after
the steps in tools/README.md:

    uv run <pages>/tools/build_current.py
"""

import csv
import io
import json
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import yaml
from PIL import Image

ROOT = Path.cwd()
PAGES = Path(__file__).resolve().parents[1]
WORK = ROOT / "build/site-render"
BOARD = ROOT / "hardware/skywatch_receiver.kicad_pcb"
FILES = PAGES / "files/current"
MEDIA = PAGES / "media/current"
RENDERS = ["assembled.jpg", "angle.jpg", "frontend.jpg", "leds.jpg"]
COPPER = {"copper-top.png": "board-top.png", "copper-bottom.png": "board-bottom.png"}

sys.path.insert(0, str(ROOT / "scripts"))
from isolation_analysis import GROUP, shapes  # noqa: E402


def load(path):
    return json.loads((ROOT / path).read_bytes())


def copper(geometry, parts):
    """Every net with its pins, pads, tracks and vias, and how much of each layer is poured."""
    pins = defaultdict(list)
    for ref, part in parts.items():
        for pin, net in part["pins"].items():
            if net:
                pins[net].append(f"{ref}.{pin}")
    nets = {
        n: dict(
            net=n,
            category="Ground" if n == "GND" else GROUP.get(n, "Digital"),
            pins=sorted(p),
            vias=[],
            tracks=[],
            pads=[],
        )
        for n, p in pins.items()
    }
    for layer, net, pin, point, _ in geometry["pads"]:
        if net in nets:
            nets[net]["pads"].append([layer, *point, pin])
    for layer, net, a, b, width in geometry["tracks"]:
        nets[net]["tracks"].append([layer, *a, *b, width])
    for net, point, *_ in geometry["vias"]:
        nets[net]["vias"].append(point)
    lands = {(pin, n["net"]) for n in nets.values() for *_, pin in n["pads"]}
    wanted = {(p, n) for n, ps in pins.items() for p in ps}
    if lands != wanted:
        raise ValueError(f"Pads differ from parts.json: {sorted(lands ^ wanted)[:5]}")
    planes = []
    for layer in geometry["layers"]:
        area = shapes([p for ly, _, ps in geometry["planes"] if ly == layer for p in ps]).area
        planes.append(dict(layer=layer, poured_area_mm2=area, poured_percent=area / 56.32))
    return [nets[k] for k in sorted(nets)], planes


def length(net):
    return sum(math.dist(t[1:3], t[3:5]) for t in net["tracks"])


def project(tag):
    """The KiCad project from the tag, with the licenses it is under."""
    name = PAGES / "current/skywatch-rev-d-kicad.zip"
    paths = ["hardware", "LICENSE", "LICENSING.md"]
    command = ["git", "archive", "--format=zip", "--prefix=skywatch-rev-d/", f"--output={name}"]
    subprocess.run([*command, tag, *paths], check=True)
    for source in ("docs/images/schematic.pdf", "hardware/parts-list.csv"):
        (PAGES / "current" / Path(source).name).write_bytes((ROOT / source).read_bytes())


def source_link(tag):
    """Point the page's full source download at the tag."""
    page = PAGES / "index.html"
    text, links = re.subn(r"(archive/refs/tags/)[^\"]+(\.zip)", rf"\g<1>{tag}\2", page.read_text())
    text, labels = re.subn(r"(<span>Tag )\S+( · hardware)", rf"\g<1>{tag}\2", text)
    if (links, labels) != (1, 1):
        raise ValueError("index.html has no single link to the full source")
    page.write_text(text)


def checksums():
    path = PAGES / "downloads/SHA256SUMS.txt"
    names = [line.split("  ", 1)[1] for line in path.read_text().splitlines()]
    path.write_text(
        "".join(f"{sha256((PAGES / n).read_bytes()).hexdigest()}  {n}\n" for n in names)
    )


def archive(checks, summary):
    """One ZIP with what an RF engineer needs to check the board without cloning the repository."""
    out = {
        "README.txt": summary.encode(),
        "audit/checks.csv": checks,
        "schematic.pdf": (ROOT / "docs/images/schematic.pdf").read_bytes(),
        "parts-list.csv": (ROOT / "hardware/parts-list.csv").read_bytes(),
        "rf-review-questions.md": (ROOT / "hardware/rf-review.md").read_bytes(),
        "order-notes.md": (ROOT / "hardware/order-template.md").read_bytes(),
    }
    for name in ("REPORT.md", "TEST_PLAN.md", "limits.yaml", "model.yaml", "radios.yaml"):
        out["audit/" + name] = (ROOT / "audit" / name).read_bytes()
    for path in sorted((ROOT / "audit/results").rglob("*.json")):
        out["audit/results/" + path.relative_to(ROOT / "audit/results").as_posix()] = (
            path.read_bytes()
        )
    for path in sorted((ROOT / "build/order/gerbers").iterdir()):
        out["gerbers/" + path.name] = path.read_bytes()
    for name in RENDERS + list(COPPER):
        out["renders/" + name] = (MEDIA / name).read_bytes()
    for path in sorted(FILES.glob("*.svg")):
        out["layers/" + path.name] = path.read_bytes()
    with ZipFile(PAGES / "current/skywatch-rev-d-kicad.zip") as kicad:
        for name in kicad.namelist():
            if not name.endswith("/"):
                out["kicad/" + name.split("/", 1)[1]] = kicad.read(name)
    for name in ("LICENSE", "LICENSING.md", "hardware/LICENSE", "hardware/NOTICE.txt"):
        if out.get("kicad/" + name) != (ROOT / name).read_bytes():
            raise ValueError(f"The KiCad download has no current {name}")
    if out["kicad/hardware/skywatch_receiver.kicad_pcb"] != BOARD.read_bytes():
        raise ValueError("The KiCad download holds another board")
    out["SHA256SUMS.txt"] = "".join(
        f"{sha256(v).hexdigest()}  {k}\n" for k, v in sorted(out.items())
    ).encode()
    with ZipFile(PAGES / "current/skywatch-rf-review.zip", "w", ZIP_DEFLATED) as z:
        for name, data in sorted(out.items()):
            info = ZipInfo("skywatch-rf-review/" + name, (2026, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, data)


def pictures():
    MEDIA.mkdir(parents=True, exist_ok=True)
    for name in RENDERS:
        (MEDIA / name).write_bytes((WORK / name).read_bytes())
    for name, source in COPPER.items():
        (MEDIA / name).write_bytes((ROOT / "docs/images" / source).read_bytes())
    for name in RENDERS + list(COPPER):
        image = Image.open(MEDIA / name)
        for size, suffix in ((1600, ".webp"), (300, ".thumb.webp")):
            small = image.copy()
            small.thumbnail((size, size), Image.Resampling.LANCZOS)
            small.save(MEDIA / (name + suffix), quality=88, method=6)
    (MEDIA / "assembled.glb").write_bytes((WORK / "assembled.glb").read_bytes())


def main():
    geometry = load("build/audit/geometry.json")
    results = load("build/audit/results.json")
    parts = load("hardware/parts.json")["parts"]
    if geometry["board_sha256"] != sha256(BOARD.read_bytes()).hexdigest():
        raise ValueError("Run make audit first: the audit is of another board")
    if len(results) < 200 or any(r["status"] in ("STALE", "NOT RUN") for r in results):
        raise ValueError("Run make audit and make audit-report TIER=3 first")
    nets, planes = copper(geometry, parts)

    FILES.mkdir(parents=True, exist_ok=True)
    for layer in geometry["layers"]:
        text = (WORK / f"layers/{layer}.svg").read_text()
        text = re.sub(r" date [\d/: ]+</title>", "</title>", text)
        (FILES / f"skywatch_receiver-{layer.replace('.', '_')}.svg").write_text(text)
    pictures()

    checks = [
        dict(
            id=r["id"],
            group=r["group"],
            status=r["status"],
            label=r["label"],
            margin=r["margin"],
            unit=r["unit"],
            summary=r["summary"],
            **{k: r["data"][k] for k in ("source", "victim", "best_margin") if k in r["data"]},
        )
        for r in results
    ]
    columns = ["id", "group", "status", "label", "margin", "unit", "best_margin", "summary"]
    table = io.StringIO()
    writer = csv.DictWriter(table, columns, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(checks)
    (FILES / "checks.csv").write_text(table.getvalue())

    by_id = {r["id"]: r for r in results}
    by_net = {n["net"]: n for n in nets}
    feeds = []
    for net, jack in (("ANT", "J2"), ("ANT2", "J3"), ("ANT3", "J4")):
        ohm = [
            float(v)
            for v in re.findall(r"([\d.]+) ohm", by_id[f"layout/impedance/{net}"]["summary"])
        ]
        corners = re.search(
            r"([\d.]+) to ([\d.]+) ohm", by_id[f"sweeps/impedance/{net}"]["summary"]
        )
        gap = re.search(r"([\d.]+) mm$", by_id[f"layout/stitching/{net}"]["summary"])
        feeds.append(
            dict(
                net=net,
                jack=jack,
                length=length(by_net[net]),
                width=sorted({t[5] for t in by_net[net]["tracks"]}),
                median_ohm=ohm[0],
                worst_ohm=ohm[1],
                corners_ohm=[float(v) for v in corners.groups()],
                via_gap_mm=float(gap[1]),
                s=by_id[f"feeds/s11/{net}"]["data"]["mhz_s11_s21"],
            )
        )
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain", "--", "hardware", "audit"]):
        raise ValueError("Commit hardware/ and audit/ first, so the page can name what it shows")
    tag = subprocess.check_output(["git", "describe", "--exact-match", "--tags"], text=True).strip()
    counts = Counter(r["status"] for r in results)
    payload = dict(
        commit=commit,
        tag=tag,
        board_sha256=geometry["board_sha256"],
        counts=counts,
        fitted=sum(1 for _ in placed(parts)),
        pins=sum(len(p["pins"]) for p in parts.values()),
        ground_vias=len(by_net["GND"]["vias"]),
        planes=planes,
        nets=nets,
        checks=checks,
        feeds=feeds,
        coupling=load("audit/results/coupling.json")["paths"],
        stackup=[
            dict(name=n, kind=k, mm=t, dk=dk, loss=df)
            for n, k, t, dk, df in geometry["stackup"]
            if t
        ],
        receivers=yaml.safe_load((ROOT / "audit/model.yaml").read_text())["receivers"],
    )
    (PAGES / "data/current.json").write_text(
        json.dumps(payload, separators=(",", ":"), allow_nan=False) + "\n"
    )
    project(tag)
    source_link(tag)
    archive(
        table.getvalue().encode(),
        f"""Skywatch receiver, RF review package

Board   Rev D, tag {tag}, commit {commit}
PCB     SHA-256 {geometry["board_sha256"]}
Audit   {len(results)} checks: {", ".join(f"{v} {k}" for k, v in counts.most_common())}

Not built or measured. Do not order from these files.

Start with audit/REPORT.md, then rf-review-questions.md. Links in those files work on GitHub:
https://github.com/vselvarajijay/skywatch-node

kicad/      The project and its own libraries, KiCad 9
gerbers/    Copper, mask, paste, silkscreen, outline and drill files
layers/     Each copper layer as an SVG, seen from above
audit/      Findings, method, limits, assumptions, every check and the raw simulation results
renders/    Illustrations. Solder, lit LEDs and some part bodies are not from the KiCad files

Licenses. Copyright 2026 the skywatch-node contributors.
  Hardware, CERN-OHL-P-2.0, in kicad/hardware/LICENSE: kicad/hardware/, gerbers/, layers/,
  renders/, schematic.pdf, parts-list.csv, order-notes.md and rf-review-questions.md.
  No warranty, see kicad/hardware/NOTICE.txt.
  Everything else, Apache-2.0, in kicad/LICENSE: audit/ and this file.
  KiCad library material, CC-BY-SA 4.0 with KiCad's exception for designs: two footprints, and
  the part models seen in renders/. kicad/LICENSING.md names them.

Labels: MEASURED FROM LAYOUT, SIMULATED, CALCULATED, ASSUMED.
UNPROVEN means a check fails with the conservative assumption and passes with the best plausible one.
""",
    )
    checksums()
    print(counts, {k: payload[k] for k in ("fitted", "pins", "ground_vias")}, len(nets), "nets")
    print([(f["net"], round(f["length"], 3), f["median_ohm"], f["corners_ohm"]) for f in feeds])


def placed(parts):
    with (ROOT / "hardware/parts-list.csv").open() as f:
        for row in csv.DictReader(f):
            for ref in row["Places"].split():
                if ref not in parts:
                    raise ValueError(ref)
                yield ref


if __name__ == "__main__":
    main()
