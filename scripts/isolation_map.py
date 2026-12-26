"""Plot B.Cu signal references and through-ground-via coverage in board coordinates."""

import csv
import json
from pathlib import Path

OUT = Path("build/isolation-audit")
INK, MUTED, TEAL, RED, GOLD = "#0c283b", "#415f70", "#007760", "#c7331e", "#ffcf7e"


def label(x, y, text, size=16, color=INK, weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
        f'font-size="{size}" font-weight="{weight}">{text}</text>'
    )


def paths(lines, color, width):
    path = "".join("M" + " ".join(f"{x:g},{y:g}" for x, y in line) for line in lines)
    return f'<path fill="none" stroke="{color}" stroke-width="{width}" d="{path}"/>'


def panel(name, x, title):
    data = json.loads((OUT / f"{name}.json").read_text())
    with (OUT / name / "summary.csv").open() as src:
        summary = next(csv.DictReader(src))
    if summary["sha256"] != data["board_sha256"]:
        raise ValueError("Recompute the audit before plotting")
    with (OUT / name / "references.csv").open() as src:
        refs = [
            r for r in csv.DictReader(src) if r["layer"] == "B.Cu" and r["category"] != "Supply"
        ]
    signals = {r["net"] for r in refs}
    summary["exposed"] = sum(float(r["off_ground_mm"]) for r in refs)
    traces = [(p, q) for ly, n, p, q, _ in data["tracks"] if ly == "B.Cu" and n in signals]
    gaps = json.loads((OUT / name / "uncovered.json").read_text())
    ties = "".join(f"M{a:g},{b:g}h.001" for n, (a, b), _, _ in data["vias"] if n == "GND")
    items = [
        label(x, 117, title, 22, weight=700),
        *(
            label(x + u * 6.5, 147, ref, 14, MUTED, 600, "middle")
            for u, ref in [(12, "J3"), (32, "J4"), (52, "J2")]
        ),
        *(
            label(x - 9, 161 + (v - 93) * 6.5, v, 13, MUTED, 400, "end")
            for v in (93, 115, 137, 159, 181)
        ),
        f'<g transform="translate({x},156) scale(6.5) translate(-100,-93)">',
        '<g clip-path="url(#board)">',
        f'<use href="#outline" fill="{GOLD}"/>',
        f'<path stroke="#e0f0ed" stroke-width="8" d="{ties}"/>',
        paths(traces, "#49667b", 0.24),
        paths(gaps, RED, 0.46),
        f'<path stroke="{TEAL}" stroke-width=".68" d="{ties}"/>',
        *(
            f'<circle cx="{a}" cy="{b}" r="{d / 2}" fill="#fff" stroke="#789" stroke-width=".1"/>'
            for (a, b), d in data["holes"]
        ),
        "</g>",
        f'<use href="#outline" stroke="{INK}" stroke-width=".2" fill="none"/>',
        "</g>",
        *(
            label(x + (u - 100) * 6.5, 751, u, 13, MUTED, 400, "middle")
            for u in (100, 116, 132, 148, 164)
        ),
    ]
    return items, summary


def main():
    a, control = panel("control", 56, "Four layers   /   In2 reference")
    b, trial = panel("trial", 535, "Six layers   /   In4 reference")
    drawing = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1344" height="838" viewBox="0 0 1344 838" '
        'font-family="Arial,Helvetica,sans-serif" stroke-linecap="round" stroke-linejoin="round">',
        "<title>Skywatch ground vias and adjacent reference under back signals</title>",
        "<desc>Compare projected return coverage on four-layer and six-layer layouts. "
        "West edge spacing remains open near U40.</desc>",
        '<defs><rect id="outline" x="100" y="93" width="64" height="88"/>'
        '<clipPath id="board"><rect x="100" y="93" width="64" height="88"/></clipPath></defs>',
        '<rect width="1344" height="838" fill="#fff"/>',
        label(48, 49, "Skywatch   /   Ground returns", 31, weight=700),
        label(
            49,
            77,
            "Back signals viewed from above   ·   KiCad coordinates in millimetres",
            17,
            MUTED,
        ),
        *a,
        *b,
        '<rect x="988" y="96" width="330" height="655" rx="12" fill="#f1f5f7"/>',
        label(1008, 133, "Geometry", 19, weight=700),
        label(1210, 133, "4L", 17, MUTED, 700, "end"),
        label(1296, 133, "6L", 17, TEAL, 700, "end"),
    ]
    metrics = [
        (171, "GND vias", "ground_vias", "d"),
        (201, "On both planes", "direct_ties", "d"),
        (231, "p95 distance (mm)", "p95_mm", ".2f"),
        (261, "Over 4 mm (%)", "over_4mm_pct", ".2f"),
        (291, "Uncovered (mm)", "exposed", ".2f"),
        (381, "West", "W_max_gap_mm", ".2f"),
        (411, "East", "E_max_gap_mm", ".2f"),
        (441, "North", "N_max_gap_mm", ".2f"),
        (471, "South", "S_max_gap_mm", ".2f"),
    ]
    for y, text, key, fmt in metrics:
        drawing.append(label(1008, y, text))
        for source, x, col in [(control, 1210, MUTED), (trial, 1296, TEAL)]:
            value = (int if fmt == "d" else float)(source[key])
            drawing.append(label(x, y, format(value, fmt), 16, col, 600, "end"))
    drawing.extend(
        [
            label(1008, 342, "Largest edge gaps (mm)", 18, weight=700),
            label(1008, 526, "Map key", 18, weight=700),
            f'<circle cx="1021" cy="561" r="4" fill="{TEAL}"/>',
            label(1046, 566, "GND via center"),
            paths([[(1010, 599), (1032, 599)]], "#49667b", 2.5),
            label(1046, 604, "Back signal"),
            paths([[(1010, 637), (1032, 637)]], RED, 4),
            label(1046, 642, "No adjacent GND fill"),
            f'<rect x="1009" y="666" width="24" height="17" rx="2" fill="{GOLD}"/>',
            label(1046, 680, "Over 4 mm from a GND via"),
            '<path d="M1008 315h288M1008 495h288" stroke="#c6d3da"/>',
            label(
                48,
                791,
                "Uncovered length excludes the signal’s own via clearances. "
                "Spacing uses nearest GND via centers and projections within 2 mm of each edge.",
                16,
            ),
            label(
                48,
                818,
                "The 4 mm band highlights sparse areas. RF isolation and receiver sensitivity "
                "still require measurements.",
                16,
                MUTED,
            ),
            "</svg>",
        ]
    )
    (OUT / "comparison.svg").write_text("\n".join(drawing) + "\n")


if __name__ == "__main__":
    main()
