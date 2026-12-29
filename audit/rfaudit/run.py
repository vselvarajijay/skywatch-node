"""Collect every result, compare with main and write the report.

    python3 -m rfaudit.run --tier 1 [--base ../main] [--work build/audit]

Exit code 1 means a limit is broken, a result is missing or stale, or a margin got worse.
With --gate new, failures that --baseline already has are listed but don't set the exit code.
"""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import yaml

from . import coexist, firmware, freqplan, layout_rules
from .common import (
    AUDIT,
    BLOCKS,
    BOARD,
    USES_MODEL,
    Result,
    apply_waivers,
    digest,
    dump,
    load,
    method,
)

SIMULATIONS = {  # file in audit/results: (tier, structure it depends on)
    "coupling": (3, "antennas"),
    "noise": (3, "all_copper"),
    "feeds": (2, "feeds"),
    "circuits": (2, "circuits"),
    "extraction": (2, "all_copper"),
    "thermal": (2, "all_copper"),
    "thermal_fine": (3, "all_copper"),
    "critical": (3, "critical"),
    "radio": (3, "model"),
    "sweeps": (3, "model"),
}


def basics(work, board_hash):
    path = work / "basics.json"
    label = "MEASURED FROM LAYOUT"
    if not path.exists():
        return [Result("basics", "basics", "NOT RUN", label, "ERC, DRC and parity were not run")]
    data = json.loads(path.read_text())
    if data["board_sha256"] != board_hash:
        return [Result("basics", "basics", "STALE", label, "ERC and DRC ran on another board file")]
    results = []
    for name, problems in data["checks"].items():
        text = f"{name}: {len(problems)} problems" + "".join(f"\n- {p}" for p in problems[:5])
        status = "FAIL" if problems else "PASS"
        results.append(Result(f"basics/{name}", "basics", status, label, text, -len(problems), ""))
    return results


def structure(geometry, name):
    """The hash a cached simulation must carry to count for this board."""
    if name == "feeds":
        return digest([layout_rules.structure_hash(geometry, n) for n in layout_rules.FEEDS])
    if name == "critical":
        return layout_rules.structure_hash(geometry, "ANT2")
    if name == "circuits":
        return sha256((BOARD.parent / "parts.json").read_bytes()).hexdigest()
    if name == "model":
        names = ("antennas", "all_copper", *layout_rules.FEEDS)
        return digest([layout_rules.structure_hash(geometry, n) for n in names])
    return layout_rules.structure_hash(geometry, name)


SOLVERS = (
    "openems-line", "openems-dipoles", "fasthenry", "fastercap", "ngspice", "elmer",
    "mom-dipoles", "mom-trace",
)  # fmt: skip


def solver_checks(folder):
    """Each solver against theory, or against another solver, from `make audit-solvers`."""
    results = []
    for name in SOLVERS:
        path, status, text, margin, unit = folder / f"{name}.json", "NOT RUN", "no result", None, ""
        if path.exists():
            r = json.loads(path.read_text())
            status = "PASS" if r["ok"] else "FAIL"
            if r.get("method") != method("solvers"):
                status = "STALE"
            margin, unit = r["allowed"] - abs(r["error"]), r["unit"]
            text = f"{r['quantity']}, {r['error']:+.2f} {unit} from the expected value"
        results.append(
            Result(
                f"solver/{name}", "solvers", status, "SIMULATED", f"{name}: {text}", margin, unit
            )
        )
    return results


def is_fresh(name, geometry, folder):
    path = folder / f"{name}.json"
    if not path.exists():
        return False
    data = json.loads(path.read_text())
    wanted = structure(geometry, SIMULATIONS[name][1]), method(name)
    return (data["structure"], data.get("method")) == wanted


def cached(geometry, tier, folder):
    """Results of slow simulations. Tier 1 reads them too, so a layout change shows as STALE."""
    results, paths = [], {}
    for name in SIMULATIONS:
        path = folder / f"{name}.json"
        if not path.exists():
            if name != "coupling":  # coexist.py reports a missing coupling result itself
                text = f"The {name} simulation has no result"
                results.append(Result(f"simulation/{name}", name, "NOT RUN", "SIMULATED", text))
            continue
        data = json.loads(path.read_text())
        stale = not is_fresh(name, geometry, folder)
        if stale:  # so that coexist.py sees it too
            data["structure"] = "stale"
        if "paths" in data:
            paths[name] = data
        for r in data.get("results", []):
            r = Result(**{k: v for k, v in r.items() if k != "waived"})
            if stale and r.status != "NOT RUN":
                r.status = "STALE"
            results.append(r)
    return results, paths


def regressions(results, baseline, limit):
    """Margins that dropped by more than the limit, and checks that disappeared."""
    before = {r["id"]: r for r in baseline}
    now = {r.id: r for r in results}
    worse = [
        (r.id, before[r.id]["margin"], r.margin)
        for r in results
        if r.margin is not None
        and before.get(r.id, {}).get("margin") is not None
        and before[r.id]["margin"] - r.margin > limit
    ]
    return worse, sorted(before.keys() - now.keys()), sorted(now.keys() - before.keys())


def renamed(baseline, retired):
    """The baseline with sources that were replaced under their new name, and a note on them."""
    notes = []
    for old, change in (retired or {}).items():
        kept, count = [], 0
        for r in baseline:
            if old not in r["id"]:
                kept.append(r)
            elif r["id"].split("/")[-1] in change["gone"] and not r["id"].startswith("frequency/"):
                count += 1
            else:
                kept.append(r | {"id": r["id"].replace(old, change["now"])})
        if kept != baseline:
            notes.append(
                f"`{old}` was replaced by `{change['now']}`: {change['why']}. "
                f"{count} of its checks ended, the others are compared under the new name."
            )
        baseline = kept
    return baseline, " ".join(notes)


def new_failures(results, baseline):
    """Blocking results that the baseline doesn't already have at least as badly.

    A missing or stale result is always new: nothing is known about it.
    """
    known = {r["id"]: r["status"] for r in baseline if not r.get("waived")}
    excused = {"FAIL": {"FAIL"}, "UNPROVEN": {"FAIL", "UNPROVEN"}}
    return [
        r
        for r in results
        if r.status in BLOCKS and not r.waived and known.get(r.id) not in excused.get(r.status, ())
    ]


def resolved(old, geometry_file, path=AUDIT / "results/baseline.json"):
    """The baseline, or the same board solved again with this commit's methods.

    When a solver changes, its numbers move even where the board does not. So the older board is
    solved once more by the new methods and kept in results/baseline.json. That file counts only
    for the board it names and only while no method has changed since.
    """
    if not (path.exists() and geometry_file.exists()):
        return old, ""
    again = json.loads(path.read_text())
    board = json.loads(geometry_file.read_text())["board_sha256"]
    if again["board_sha256"] != board or again["methods"] != solver_methods():
        return old, ""
    note = "Simulation methods changed, so main's board was solved again with the new ones."
    return again["results"], note


def solver_methods():
    return {n: method(n) for n in (*SIMULATIONS, "solvers") if n not in USES_MODEL}


def flatten(value, name=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from flatten(v, f"{name}.{k}" if name else str(k))
    elif isinstance(value, list) and any(isinstance(v, dict) for v in value):
        for i, v in enumerate(value):
            yield from flatten(v, f"{name}[{i}]")
    else:
        yield name, value


def changed_rules(base):
    """Every limit, waiver or model input that differs from the base commit, for review."""
    lines = []
    for name in ("limits.yaml", "waivers.yaml", "model.yaml"):
        path = base / "audit" / name
        if not path.exists():
            lines.append(f"{name} is new")
            continue
        old, new = (dict(flatten(v)) for v in (yaml.safe_load(path.read_text()), load(name)))
        for key in sorted(old.keys() | new.keys()):
            if old.get(key) != new.get(key) and not key.endswith((".why", ".source")):
                lines.append(f"{name}, {key}: {old.get(key)} to {new.get(key)}")
    return lines


def cell(result):
    if result is None:
        return "·"
    marks = {"FAIL": "✗", "UNPROVEN": "?", "ASSUMED": "~", "PASS": "✓", "STALE": "STALE"}
    return f"{marks[result.status]} {result.margin:+.0f}"


def gate_note(fresh):
    if fresh is None:
        return []
    note = "This check fails only for problems that main doesn't have yet. The known ones below"
    note += " still block a release."
    found = [f"- NEW {r.status} `{r.id}`: {r.summary.splitlines()[0]}" for r in fresh]
    return [note, "", *(found or ["No new failures."]), ""]


def summary(results, tier, problems, change, rules=(), fresh=None):
    failed = [r for r in results if r.status in BLOCKS and not r.waived]
    counts = Counter(r.status for r in results)
    lines = [
        f"# RF audit, tier {tier}: {'BLOCKED' if failed or problems or change[0] else 'PASS'}",
        "",
        ", ".join(f"{n} {s}" for s, n in counts.most_common()),
        "",
        *gate_note(fresh),
        "## Coexistence matrix",
        "",
        "Worst margin in dB of each source against each receiver. Negative breaks a limit.",
        "✗ fails even with the best plausible inputs. ? fails with conservative ones, because an"
        " input is unknown. ~ meets the limit with assumed inputs. ✓ passes.",
        "",
    ]
    cells = coexist.matrix(results)
    victims = list(dict.fromkeys(v for row in cells.values() for v in row))
    lines += ["| Source | " + " | ".join(victims) + " |", "|---" * (len(victims) + 1) + "|"]
    for source, row in cells.items():
        lines.append(f"| {source} | " + " | ".join(cell(row.get(v)) for v in victims) + " |")
    pairs = [r for row in cells.values() for r in row.values() if r.data["source"] != "everything"]
    lines += ["", "## Worst five pairs", ""]
    for r in sorted(pairs, key=lambda r: r.margin)[:5]:
        lines.append(f"1. **{r.margin:+.1f} dB** {r.status} [{r.label}] {r.summary} ({r.group})")
    worse, gone, new = change[:3]
    lines += ["", "## Changes against main", ""]
    if change[3]:
        lines += [change[3], ""]
    lines += [f"- WORSE {name}: {a:+.2f} to {b:+.2f}" for name, a, b in worse]
    lines += [f"- Check disappeared: {name}" for name in gone]
    lines += [f"- New check: {name}" for name in new[:20]]
    if not (worse or gone or new) and "NOT checked" not in change[3]:
        lines.append("Nothing moved by more than the limit.")
    if rules:
        lines += ["", "## Changed limits, waivers and inputs. Review each one", ""]
        lines += [f"- {line}" for line in rules]
    lines += ["", "## Blocking results", "", "| Status | Check | Margin | Label | Finding |"]
    lines.append("|---|---|---|---|---|")
    for r in sorted(failed, key=lambda r: (r.status, r.margin if r.margin is not None else 0)):
        margin = "" if r.margin is None else f"{r.margin:+.2f} {r.unit}"
        text = r.summary.replace("\n", " ")
        lines.append(f"| {r.status} | `{r.id}` | {margin} | {r.label} | {text} |")
    waived = [r for r in results if r.waived]
    if waived:
        lines += ["", "## Waived", "", *(f"- `{r.id}`: {r.waived}" for r in waived)]
    if problems:
        lines += ["", "## Waiver problems", "", *(f"- {p}" for p in problems)]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tier", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--work", type=Path, default=Path("build/audit"))
    parser.add_argument("--results", type=Path, default=AUDIT / "results")
    parser.add_argument("--base", type=Path, help="checkout of the commit to compare with")
    parser.add_argument("--baseline", type=Path, help="results.json to compare with")
    parser.add_argument("--write-baseline", type=Path, help="save as results/baseline.json")
    parser.add_argument("--gate", choices=("all", "new"), default="all")
    parser.add_argument("--fresh", choices=SIMULATIONS, help="exit 0 if this cache is valid")
    parser.add_argument("--board", type=Path, default=BOARD)
    args = parser.parse_args(argv)

    limits = load("limits.yaml")
    board_hash = sha256(args.board.read_bytes()).hexdigest()
    geometry = json.loads((args.work / "geometry.json").read_text())
    if geometry["board_sha256"] != board_hash:
        raise SystemExit("geometry.json belongs to another board file. Run `make audit`.")
    if args.fresh:
        raise SystemExit(not is_fresh(args.fresh, geometry, args.results))
    results = basics(args.work, board_hash)
    results += layout_rules.check(geometry, limits)
    results += freqplan.check(freqplan.sources(geometry))
    results += firmware.check(load("model.yaml"))
    results += solver_checks(args.results / "solvers")
    simulated, paths = cached(geometry, args.tier, args.results)
    hashes = [layout_rules.structure_hash(geometry, n) for n in ("antennas", "all_copper")]
    model = coexist.Model(
        geometry,
        load("model.yaml"),
        limits,
        paths.get("coupling"),
        hashes[0],
        paths.get("noise"),
        hashes[1],
    )
    results += model.run() + simulated
    ids = Counter(r.id for r in results)
    if twice := [i for i, n in ids.items() if n > 1]:
        raise SystemExit(f"Two results share a name: {twice}")

    problems = apply_waivers(results, load("waivers.yaml")["waivers"])
    baseline = args.baseline or (args.base and args.base / "build/audit/results.json")
    rules = changed_rules(args.base) if args.base and (args.base / "audit").exists() else []
    if baseline and baseline.exists():
        limit = limits["coexistence"]["regression_db"]["max_drop"]
        old, note = json.loads(baseline.read_text()), ""
        if args.base:
            old, note = resolved(old, args.base / "build/audit/geometry.json")
        old, moved = renamed(old, load("model.yaml").get("retired"))
        note = " ".join(filter(None, (note, moved)))
        change = (*regressions(results, old, limit), note)
    else:
        old = None
        change = ([], [], [], "No result from main to compare with. Regressions were NOT checked.")
    args.work.mkdir(parents=True, exist_ok=True)
    (args.work / "results.json").write_text(json.dumps(dump(results), indent=1))
    if args.base and old is not None:  # tier 2 compares with the same thing
        (args.work / "baseline.json").write_text(json.dumps(old, indent=1))
    if args.write_baseline:
        saved = {"board_sha256": board_hash, "methods": solver_methods(), "results": dump(results)}
        args.write_baseline.write_text(json.dumps(saved, indent=1) + "\n")
    # Without a baseline nothing is known, so every failure counts.
    fresh = new_failures(results, old) if args.gate == "new" and old is not None else None
    text = summary(results, args.tier, problems, change, rules, fresh)
    (args.work / "summary.md").write_text(text)
    print(text)
    blocked = any(r.status in BLOCKS and not r.waived for r in results)
    if fresh is not None:
        blocked = bool(fresh)
    raise SystemExit(int(blocked or bool(problems) or bool(change[0]) or bool(change[1])))


if __name__ == "__main__":
    main()
