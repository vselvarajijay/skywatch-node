#!/usr/bin/env python3
"""Build the review downloads using Python 3.10+ and Git. No network or CAD writes.

Use a Git checkout containing design commit 313abe6, plus the published review.zip
and the twelve renderings in the gh-pages media directory. Run from the Pages tree:

    python3 tools/make_review_downloads.py --source /path/to/skywatch-node

The default output goes to build/downloads. The pinned raw evidence is read from
the old review.zip because openEMS probe files do not live on the source branch.
The original Skywatch-six-layer-review-313abe6.zip also works as --evidence.
--projects-only creates the two CAD archives without any other inputs.
"""

import argparse
import json
import posixpath
import re
import subprocess
import tarfile
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE = "313abe6c19ce187fc5179da1ec9b3e2a8c2d1ca8"
EVIDENCE_HASH = "a1f5ea9c0aa05bb67dd7a3ea854d678b2dfcf5b999aac9dc56095f08b30b3940"
REPO = "https://github.com/vselvarajijay/skywatch-node"
STUDY = "docs/rev-e/six-layer/"
BASE = "skywatch_receiver"
RENDERS = (
    "skywatch-angle.png",
    "skywatch-top.png",
    "skywatch-detail.png",
    "trial-assembled.jpg",
    "trial-angle.jpg",
    "trial-top.png",
    "control-top.png",
    "trial-bottom.png",
    "control-bottom.png",
    "comparison.png",
    "changes.svg",
    "changes.png",
)
CAD = (
    "fp-lib-table",
    "sym-lib-table",
    "skywatch.kicad_sym",
    "skywatch.pretty",
    BASE + ".kicad_pro",
    BASE + ".kicad_sch",
    BASE + ".kicad_pcb",
)
PATHS = [
    "README.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "Makefile",
    "pyproject.toml",
    "uv.lock",
    "docs/images",
    "docs/rev-e",
    "docs/rf-audit",
    "docs/protocol.md",
    "sdk/test-vectors.json",
    "scripts",
    "tests",
    "firmware",
    *(
        "hardware/" + name
        for name in (
            *CAD,
            "README.md",
            "rf-review.md",
            "parts.json",
            "parts-list.csv",
            "routing.json",
            "airband-routing.json",
            "skywatch-logo.svg",
        )
    ),
]


def require(test, label):
    if not test:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def manifest(entries):
    return "".join(f"{digest(v)}  {k}\n" for k, v in sorted(entries.items())).encode()


def sources(root):
    archive = subprocess.check_output(
        ["git", "-C", str(root), "archive", "--format=tar", SOURCE, "--", *PATHS]
    )
    with tarfile.open(fileobj=BytesIO(archive), mode="r:") as tree:
        return {item.name: tree.extractfile(item).read() for item in tree if item.isfile()}


def evidence(path):
    with ZipFile(path) as z:
        entries = {}
        for info in z.infolist():
            name = info.filename.removeprefix("Skywatch-review/")
            if (
                name.startswith(("openEMS/", "calculations/"))
                or name == "development-kit-builds.txt"
            ):
                require(info.file_size < 2_000_000 and name not in entries, name)
                entries[name] = z.read(info)
    require(digest(manifest(entries)) == EVIDENCE_HASH, "Unrecognized raw evidence")
    return entries


def publish(output, label, root, entries):
    destination = output / (label + ".zip")
    output.mkdir(parents=True, exist_ok=True)
    files = {**entries, "SHA256SUMS.txt": manifest(entries)}
    package = BytesIO()
    with ZipFile(package, "w") as archive:
        for name, contents in sorted(files.items()):
            require(posixpath.normpath(name) == name and not name.startswith(("/", "../")), name)
            require(
                not re.search(r"\.(?:gbr|drl|stl|step|3mf|bin|pos|kicad_prl|zip)$", name, re.I),
                name,
            )
            info = ZipInfo(f"{root}/{name}", (2026, 12, 26, 21, 24, 50))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, contents, compress_type=ZIP_DEFLATED, compresslevel=8)
    with ZipFile(package) as archive:
        require(len(archive.namelist()) == len(files), "File count")
        for name, value in files.items():
            require(archive.read(f"{root}/{name}") == value, name)
    data = package.getvalue()
    destination.write_bytes(data)
    print(f"{digest(data)}  {destination.name}  {len(data):,} bytes")


def fix_links(files):
    """Keep internal review links offline. Direct omitted SDK and historical notes to GitHub."""

    def fix(match):
        href = match[1]
        if "://" in href or href.startswith("#"):
            return match[0]
        part, sep, anchor = href.partition("#")
        path = posixpath.normpath(posixpath.join(posixpath.dirname(name), part))
        if path in files or any(k.startswith(path + "/") for k in files):
            return match[0]
        require(
            path
            in {
                "hardware/order-template.md",
                "hardware/builder-notes.txt",
                "sdk",
                "sdk/android",
                "sdk/python",
                "sdk/react-native",
                "sdk/swift",
            },
            path,
        )
        kind = "tree" if path.startswith("sdk") else "blob"
        return f"]({REPO}/{kind}/{SOURCE}/{path}{sep}{anchor})"

    for name, data in files.items():
        if name.endswith(".md"):
            files[name] = re.sub(r"\]\(([^)]+)\)", fix, data.decode()).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("."))
    parser.add_argument("--media", type=Path, default=Path("media"))
    parser.add_argument("--evidence", type=Path, default=Path("downloads/review.zip"))
    parser.add_argument("--out", type=Path, default=Path("build/downloads"))
    parser.add_argument("--projects-only", action="store_true")
    args = parser.parse_args()
    files = sources(args.source)
    proof = json.loads(files[STUDY + "proof.json"])
    require(
        proof["pins"] == 527
        and proof["control_net_sha256"] == proof["trial_net_sha256"]
        and not any(proof["findings"].values()),
        "Design comparison",
    )
    common = {
        k.removeprefix("hardware/"): v
        for k, v in files.items()
        if k.startswith("hardware/") and k.split("/")[1] in CAD
    }
    for name, title in [("trial", "Six-layer trial"), ("control", "Four-layer control")]:
        source = STUDY + "trial/" if name == "trial" else "hardware/"
        review = STUDY + name + "/"
        project = {**common, BASE + ".kicad_pcb": files[source + BASE + ".kicad_pcb"]}
        for field, kind in (
            (name, ".kicad_pcb"),
            ("rules", ".kicad_pro"),
            ("schematic", ".kicad_sch"),
        ):
            require(digest(project[BASE + kind]) == proof[field], name + " " + field)
        require(len([n for n in project if n.endswith(".kicad_mod")]) == 8, "Custom footprints")
        files.update({source + n: data for n, data in project.items()})
        project.update(
            {
                "LICENSE": files["LICENSE"],
                "checks/proof.json": files[STUDY + "proof.json"],
                "checks/erc.json": files[review + "erc.json"],
                "checks/drc.json": files[review + "drc.json"],
            }
        )
        project["README.md"] = f"""# Skywatch · {title}

**Engineering review only. Fabrication is on hold.** Extract this entire folder and open
`skywatch_receiver.kicad_pro` in KiCad 9.0.9 with the standard KiCad 9 symbol and footprint
libraries installed. The custom symbol, footprint library and both local library tables are included.

The two variants share the Rev D schematic, placement and project rules. Verify the board
against the **{name}** SHA-256 in [the comparison](checks/proof.json). [ERC](checks/erc.json)
and [DRC](checks/drc.json) check connectivity and rule compliance. RF performance, power
sequencing, assembly processes and independent approval remain open.

[Review the decisions and copper views]({REPO}/tree/{SOURCE}/docs/rev-e/six-layer)
""".encode()
        publish(args.out, name + "-kicad", "Skywatch-" + name, project)
    if args.projects_only:
        return
    files.update(evidence(args.evidence))
    for name in RENDERS:
        files["renders/" + name] = (args.media / name).read_bytes()
    files["START-HERE.md"] = f"""# Skywatch · Independent RF review

**Prototype on hold.** No fabrication or assembly release. Start with the [six-phase status](docs/rev-e/six-layer/README.md),
[decisions for independent review](docs/rev-e/engineering-review.md), [T01–T18 worksheet](docs/rev-e/rev-e-tests.csv)
and [open acceptance tests](docs/rev-e/acceptance.csv).

## Compare the boards

Extract the whole folder. Open the project in KiCad 9.0.9 with the standard KiCad 9 libraries installed.
Both boards retain the Rev D circuit and placement. The custom libraries and project rules are included.

| View | Four-layer control | Six-layer trial |
|---|---|---|
| KiCad | [Control project](hardware/skywatch_receiver.kicad_pro) | [Trial project](docs/rev-e/six-layer/trial/skywatch_receiver.kicad_pro) |
| Assembled | [Top](docs/images/board-assembled.jpg) · [Portrait](renders/skywatch-top.png) · [Angled](renders/skywatch-angle.png) · [Detail](renders/skywatch-detail.png) | [Top](renders/trial-assembled.jpg) · [Angled](renders/trial-angle.jpg) |
| Traces highlighted | [Top](renders/control-top.png) · [Bottom](renders/control-bottom.png) | [Top](renders/trial-top.png) · [Bottom](renders/trial-bottom.png) |

[Side by side](renders/comparison.png) · [Route changes](renders/changes.svg) · [Ground map](docs/rev-e/isolation-comparison.svg) · [Copper layers and checks](docs/rev-e/six-layer/README.md#copper-from-kicad)

[Control enclosure](docs/images/case-front.jpg) · [Antenna openings](docs/images/case-antennas.jpg) · [Board fit](docs/images/case-board.jpg) · [Open case](docs/images/case-open.jpg)

The assembled views illustrate component bodies, solder and lighting. The track views highlight copper through the mask for inspection. The existing enclosure models obstruct J2 and J3. Do not print the old case.

## Review the evidence

- [Shared schematic](docs/images/schematic.pdf), [parts list](hardware/parts-list.csv), [net comparison](docs/rev-e/six-layer/proof.json) and [stack assumptions](docs/rev-e/plan.md#six-layer-starting-point)
- [RF and USB width estimates](docs/rev-e/trace-field.md), [reference coverage](docs/rev-e/isolation-review.md) and [J3 launch and coupling simulations](docs/rev-e/em-trial.md)
- [All 21 solver cases](docs/rev-e/six-layer/em-responses.csv), including test fixtures. The openEMS folder contains the raw solver data. These values do not measure assembled receiver performance.
- [C5 trials](docs/rev-e/c5-bench.md) and [build fingerprints](development-kit-builds.txt). No hardware capture or flash image is included.
- [Full source at 313abe6]({REPO}/tree/{SOURCE}). Use that checkout for builds, SDKs and historical notes. The included source excerpts support review.

To verify this archive, run `shasum -a 256 -c SHA256SUMS.txt` from its extracted root before opening KiCad.
""".encode()
    fix_links(files)
    publish(args.out, "review", "Skywatch-review", files)


if __name__ == "__main__":
    main()
