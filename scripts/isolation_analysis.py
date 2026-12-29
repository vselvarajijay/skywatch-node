# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2.0,<3", "scipy>=1.14,<2", "shapely>=2.1,<3"]
# ///
"""Audit outer signal references, via coverage and parallel runs. See isolation-review.md."""

import argparse
import csv
import json
import math
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path

import numpy as np
import shapely as sh
from scipy.spatial import cKDTree

OUTPUT = Path("build/isolation-audit")
FEEDS = "ANT ANT2 ANT3".split()
AIRCRAFT = """ANT2_LPF HPF_MID AMP_IN AMP_OUT SPLIT_IN SPLIT_A SPLIT_B SAW_A SAW_B
              ADSB_RF UAT_RF""".split()
VOICE = """BPF1_MID BPF1_OUT LNA_IN LNA_OUT BPF2_IN BPF2_MID BPF2_OUT MIX_RF MIX_RF_LC
        MIX_IF MIX_IF_LC IF1 ATT_IN ATT_OUT ATT_THRU ATT_IF XF_IN XF_OUT XF_50
        IFA_IN IFA_OUT IFA_PAD IF2 IF_HI AMI""".split()
OSC = "CLK_LO LO_A LO_B LO_IN XA XB CLK_32K SI_RCLK".split()
AUDIO = "I2S_BCLK SI_BCLK I2S_FS SI_FS SI_DOUT I2S_DIN".split()
USB = "USB_DP USB_DM USB_DP_C USB_DM_C".split()
POWER = """+3V3 +5V 5V_R 3V3_A 3V3_AMP 3V3_R 3V3_CLK 3V3_LNA 3V3_MIX MIX_VPOS
           SW_VDD IFA_BIAS IFA_SUPPLY BUCK_SW BUCK_FB""".split()
GROUPS = {
    "Feeds": FEEDS,
    "Aircraft": AIRCRAFT,
    "Voice": VOICE,
    "Oscillator": OSC,
    "Audio": AUDIO,
    "USB": USB,
    "Supply": POWER,
}
GROUP = {net: k for k, nets in GROUPS.items() for net in nets}


def write(path, rows):
    with path.open("w", newline="") as f:
        columns = csv.DictWriter(f, rows[0], lineterminator="\n")
        columns.writeheader()
        for row in rows:
            columns.writerow(
                {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}
            )


def shapes(outlines):
    # KiCad connects voids to zone outlines with zero-width cuts.
    return sh.union_all([sh.Polygon(p).buffer(0) for p in outlines])


def ground(data):
    result = {}
    for layer in data["layers"]:
        merged = shapes(
            [p for ly, n, ps in data["planes"] if ly == layer and n == "GND" for p in ps]
        )
        if not merged.is_empty:
            sh.prepare(merged)
            result[layer] = merged
    return result


def conductors(data, face):
    parts = defaultdict(list)
    for ly, n, p, q, w in data["tracks"]:
        if ly == face:
            parts[n].append(sh.LineString([p, q]).buffer(w / 2))
    for ly, n, _, _, ps in data["pads"]:
        if ly == face and n:
            parts[n].append(shapes(ps))
    for n, p, w, _ in data["vias"]:
        parts[n].append(sh.Point(p).buffer(w / 2))
    for ly, n, ps in data["planes"]:
        if ly == face:
            parts[n].append(shapes(ps))
    return {n: sh.union_all(ps) for n, ps in parts.items()}


def coverage(data, grounds, copper, folder):
    if not np.allclose(data["bounds"], [[99.95, 92.95], [164.05, 181.05]], rtol=0, atol=1e-6):
        raise ValueError("Check perimeter definition including edge stroke")
    vias = np.array([p for n, p, _, _ in data["vias"] if n == "GND"])
    x, y = np.meshgrid(np.arange(100.125, 164, 0.25), np.arange(93.125, 181, 0.25))
    valid = np.ones_like(x, dtype=bool)
    for (cx, cy), d in data["holes"]:
        valid &= np.hypot(x - cx, y - cy) > d / 2
    points = np.column_stack((x[valid], y[valid]))
    distances = cKDTree(vias).query(points)[0]
    worst = points[distances.argmax()]
    print(
        f"GND vias {len(vias)}. Grid {len(points)} points. Median, p95, max (mm)",
        np.round(np.percentile(distances, [50, 95, 100]), 3),
        "at",
        worst,
    )
    sheets = []
    direct = np.ones(len(vias), dtype=bool)
    for ly in data["layers"]:
        net_polys = defaultdict(list)
        for layer, n, ps in data["planes"]:
            if layer == ly:
                net_polys[n].extend(ps)
        ground = grounds.get(ly, sh.Polygon())
        regions = sh.get_parts(copper[ly]["GND"] if ly in copper else ground)
        largest = max(sh.get_parts(ground), key=lambda p: p.area, default=sh.Polygon())
        without_tie = sum(not sh.intersects_xy(r, *vias.T).any() for r in regions)
        ties = sh.intersects_xy(largest, *vias.T)
        if ly in (data["layers"][1], data["layers"][-2]):
            direct &= ties
        area = sh.union_all([shapes(ps) for ps in net_polys.values()]).area
        sheets.append(
            dict(
                layer=ly,
                poured_area_mm2=area,
                poured_percent=area * 100 / (64 * 88),
                ground_area_mm2=ground.area,
                largest_ground_mm2=largest.area,
                ties_largest=int(ties.sum()),
                regions=len(regions),
                no_tie=without_tie,
            )
        )
    write(folder / "planes.csv", sheets)
    print(f"Centers in both largest reference fills {direct.sum()}")
    summary = dict(
        sha256=data["board_sha256"],
        ground_vias=len(vias),
        direct_ties=int(direct.sum()),
        points=len(points),
        median_mm=np.median(distances),
        p95_mm=np.percentile(distances, 95),
        max_mm=distances.max(),
        x=worst[0],
        y=worst[1],
        over_4mm_pct=np.mean(distances > 4) * 100,
    )
    edges = []
    for name, axis, edge, start, end in [
        ("W", 0, 100, 93, 181),
        ("E", 0, 164, 93, 181),
        ("N", 1, 93, 100, 164),
        ("S", 1, 181, 100, 164),
    ]:
        v = vias[abs(vias[:, axis] - edge) <= 2, 1 - axis]
        bounds = sorted([start, *v, end])
        gaps = np.diff(bounds)
        i = gaps.argmax()
        summary[name + "_max_gap_mm"] = gaps[i]
        print(f"{name} {len(v)} centers, max gap {gaps[i]:.3f} from {bounds[i]} to {bounds[i + 1]}")
        edges.extend(
            dict(edge=name, wall_coordinate_mm=edge, start_mm=a, end_mm=b, gap_mm=b - a)
            for a, b in zip(bounds, bounds[1:])
        )
    write(folder / "edges.csv", edges)
    for mask, desc in [(np.ones(len(vias), dtype=bool), "all"), (direct, "reference")]:
        if not mask.any():
            continue
        tree = cKDTree(vias[mask])
        via_distances = []
        for n, pt, _, _ in data["vias"]:
            if n != "GND":
                dist, index = tree.query(pt)
                near = vias[mask][index]
                via_distances.append(
                    dict(
                        net=n,
                        via_x=pt[0],
                        via_y=pt[1],
                        ground_x=near[0],
                        ground_y=near[1],
                        distance_mm=dist,
                    )
                )
        write(
            folder / f"transitions-{desc}.csv",
            sorted(via_distances, key=lambda v: -v["distance_mm"]),
        )
    return summary


def keepouts(data, faces, folder):
    # Rectangles in board coordinates from the KiCad exclusions and U40 overhang.
    protected = {
        "U40": sh.box(101, 181, 119, 187),
        "J5": sh.box(121.425, 95.05, 123.515, 96.95),
        "U24A": sh.box(116.65, 128.399, 119.151, 134.245),
        "U24B": sh.box(116.65, 142.355, 119.151, 145.695),
    }
    rows = []
    barrels = [sh.Point(p).buffer(w / 2) for _, p, w, _ in data["vias"]]
    for ly in data["layers"]:
        if ly in faces:
            copper = list(faces[ly].values())
        else:
            copper = barrels + [shapes(ps) for layer, _, ps in data["planes"] if layer == ly]
        for item, box in protected.items():
            if item.startswith("U24") and ly != "F.Cu":
                continue
            nearby = [c for c in copper if box.intersects(c)]
            area = sh.union_all(nearby).intersection(box).area
            rows.append(dict(item=item, layer=ly, overlap_mm2=area))
    write(folder / "keepouts.csv", rows)


def references(data, grounds, folder):
    layers = data["layers"]
    refs = {"F.Cu": layers[1], "B.Cu": layers[-2]}
    main = {ly: max(sh.get_parts(grounds[ref]), key=lambda p: p.area) for ly, ref in refs.items()}
    vias = defaultdict(list)
    for n, pt, w, _ in data["vias"]:
        vias[n].append(sh.Point(pt).buffer(w / 2 + 0.31, quad_segs=48))
    collars = {n: sh.union_all(items) for n, items in vias.items()}
    paths = defaultdict(list)
    for ly, net, p, q, w in data["tracks"]:
        if net != "GND":
            if ly not in refs:
                raise ValueError(f"Review internal track references for {net} on {ly}")
            paths[ly, net].append((sh.LineString([p, q]), w))
    rows = []
    exposed_signals = []
    for (ly, net), tracks in sorted(paths.items()):
        ground = grounds[refs[ly]]
        length = sum(line.length for line, _ in tracks)
        axis = sh.MultiLineString([line for line, _ in tracks])
        envelope = sh.union_all([line.buffer(w / 2) for line, w in tracks])
        raw = axis.difference(ground)
        off = raw
        off_main = axis.difference(main[ly])
        if net in collars:
            off = raw.difference(collars[net])
            off_main = off_main.difference(collars[net])
            envelope = envelope.difference(collars[net])
        exposed = sh.Polygon() if ground.covers(envelope) else envelope.difference(ground)
        loc = sh.get_parts(sh.line_merge(off))
        if ly == "B.Cu" and net not in POWER:
            exposed_signals.extend(list(line.coords) for line in loc if line.length)
        longest = max(loc, key=lambda x: x.length, default=sh.LineString())
        center = longest.interpolate(0.5, normalized=True) if longest.length else exposed.centroid
        rows.append(
            dict(
                layer=ly,
                net=net,
                category=GROUP.get(net, "Other"),
                reference=refs[ly],
                widths_mm=" ".join(map(str, sorted({w for _, w in tracks}))),
                length_mm=length,
                raw_uncovered_mm=raw.length,
                off_ground_mm=off.length,
                outside_main_mm=off_main.length,
                longest_off_ground_mm=longest.length,
                off_ground_mm2=exposed.area,
                x=center.x if not center.is_empty else "",
                y=center.y if not center.is_empty else "",
            )
        )
    write(folder / "references.csv", rows)
    (folder / "uncovered.json").write_text(json.dumps(exposed_signals))
    lands = []
    for ly, net, ref, pt, polygons in data["pads"]:
        if net not in GROUP or net in POWER:
            continue
        pad = shapes(polygons)
        off = pad.difference(grounds[refs[ly]])
        lands.append(
            dict(
                layer=ly,
                net=net,
                pad=ref,
                x=pt[0],
                y=pt[1],
                area_mm2=pad.area,
                off_ground_mm2=off.area,
            )
        )
    write(folder / "lands.csv", sorted(lands, key=lambda r: -r["off_ground_mm2"]))
    for ly in refs:
        for group in [*GROUPS, "Other"]:
            nets = [r for r in rows if r["layer"] == ly and r["category"] == group]
            if not nets:
                continue
            totals = tuple(
                round(sum(r[k] for r in nets), 4)
                for k in ("length_mm", "raw_uncovered_mm", "off_ground_mm", "off_ground_mm2")
            )
            print(ly, group, *totals)


def parallel(data, grounds, folder):
    rows = []
    tracks = [t for t in data["tracks"] if t[1] != "GND"]
    for (ly, n, a, b, w), (j, m, x, y, t) in combinations(tracks, 2):
        if ly != j or n == m or n in USB and m in USB:
            continue
        dx, dy = b[0] - a[0], b[1] - a[1]
        s = math.hypot(dx, dy)
        if s <= 0 or abs(dx * (y[1] - x[1]) - dy * (y[0] - x[0])) > 1e-5:
            continue
        ux, uy = dx / s, dy / s
        lo, hi = sorted((p[0] - a[0]) * ux + (p[1] - a[1]) * uy for p in (x, y))
        start, end = max(lo, 0), min(hi, s)
        overlap = end - start
        offset = (x[0] - a[0]) * uy - (x[1] - a[1]) * ux
        gap = abs(offset) - (w + t) / 2
        if overlap < 0.2 or gap > 2.5:
            continue
        if gap <= 0:
            raise ValueError(f"Unexpected overlapping traces {n}, {m} on {ly} at {a}, {x}")
        left = np.array([a[0] + ux * start, a[1] + uy * start])
        right = np.array([a[0] + ux * end, a[1] + uy * end])
        shift = np.array([uy * offset, -ux * offset])
        line = sh.LineString([left + shift / 2, right + shift / 2])
        rows.append(
            dict(
                layer=ly,
                net_a=n,
                net_b=m,
                gap_mm=gap,
                overlap_mm=overlap,
                length_over_gap=overlap / gap,
                midpoint_gnd_fill_mm=line.intersection(grounds[ly]).length,
                ax0=left[0],
                ay0=left[1],
                ax1=right[0],
                ay1=right[1],
                bx0=left[0] + shift[0],
                by0=left[1] + shift[1],
                bx1=right[0] + shift[0],
                by1=right[1] + shift[1],
            )
        )
    write(folder / "parallel.csv", sorted(rows, key=lambda r: -r["length_over_gap"]))


def proximity(faces, folder):
    # Compare full outlines. Include via lands even if the track is on the opposite face.
    rows = []
    for face, copper in faces.items():
        for n, a in copper.items():
            if n not in FEEDS + AIRCRAFT + VOICE + OSC + USB:
                continue
            for m, b in copper.items():
                if n == m or m == "GND" or m.startswith("unconnected-"):
                    continue
                line = sh.shortest_line(a, b)
                (ax, ay), (bx, by) = line.coords
                rows.append(
                    dict(
                        layer=face,
                        net=n,
                        other=m,
                        group=GROUP.get(m, "Other"),
                        gap_mm=line.length,
                        ax=ax,
                        ay=ay,
                        bx=bx,
                        by=by,
                    )
                )
    write(folder / "proximity.csv", sorted(rows, key=lambda r: r["gap_mm"]))


def feeds(data, top, folder):
    rows = []
    sh.prepare(top)
    vias = sh.points([p for n, p, _, _ in data["vias"] if n == "GND"])
    for name in FEEDS:
        segments = [(p, q, w) for ly, n, p, q, w in data["tracks"] if ly == "F.Cu" and n == name]
        (width,) = {w for _, _, w in segments}
        line = sh.line_merge(sh.MultiLineString([(a, b) for a, b, _ in segments]))
        if line.geom_type != "LineString":
            raise ValueError(f"Check feed topology on {name}")
        pads = shapes(
            [p for ly, n, _, _, ps in data["pads"] if ly == "F.Cu" and n == name for p in ps]
        )

        def normal(s, path=line):
            a = sh.get_coordinates(sh.line_interpolate_point(path, np.maximum(0, s - 0.001)))
            b = sh.get_coordinates(sh.line_interpolate_point(path, s + 0.001))
            dx, dy = (b - a).T
            return np.column_stack((-dy, dx)) / np.hypot(dx, dy)[:, None]

        s = np.arange(0.025, line.length, 0.05)
        pts = sh.line_interpolate_point(line, s)
        off_pad = ~sh.intersects(pads, pts)
        xy = sh.get_coordinates(pts)[off_pad]
        side = normal(s[off_pad]) * (1 + width / 2)
        both = np.ones(len(xy), dtype=bool)
        nearby = vias[sh.dwithin(line, vias, 1.5)]
        at = sh.line_locate_point(line, nearby)
        vxy = sh.get_coordinates(nearby) - sh.get_coordinates(sh.line_interpolate_point(line, at))
        offset = (vxy * normal(at)).sum(axis=1)
        gaps = []
        for sign in (-1, 1):
            rays = sh.linestrings(np.stack([xy, xy + sign * side], axis=1))
            both &= sh.intersects(top, rays)
            centers = np.sort(at[sign * offset > 0])
            gaps.append(np.diff(np.r_[0, centers, line.length]).max())
        rows.append(
            dict(
                net=name,
                length_mm=line.length,
                width_mm=width,
                samples=len(xy),
                missing_side_ground=int((~both).sum()),
                missing_xy_mm=" ".join(f"({x:.3f},{y:.3f})" for x, y in xy[~both]),
                via_gap_mm=max(gaps),
            )
        )
    write(folder / "feeds.csv", rows)


def run(name, board):
    data = json.loads((OUTPUT / f"{name}.json").read_text())
    if sha256(board.read_bytes()).hexdigest() != data["board_sha256"]:
        raise ValueError("Stale extraction. Re-run isolation_extract.py.")
    print(name, data["board_sha256"])
    folder = OUTPUT / name
    folder.mkdir(exist_ok=True)
    if len(data["layers"]) != {"control": 4, "trial": 6}[name]:
        raise ValueError("Unexpected layer count for board")
    planes = ground(data)
    faces = {ly: conductors(data, ly) for ly in ("F.Cu", "B.Cu")}
    summary = coverage(data, planes, faces, folder)
    keepouts(data, faces, folder)
    references(data, planes, folder)
    proximity(faces, folder)
    feeds(data, faces["F.Cu"]["GND"], folder)
    parallel(data, planes, folder)
    write(folder / "summary.csv", [summary])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=["control", "trial"])
    parser.add_argument("board", type=Path)
    args = parser.parse_args()
    run(args.name, args.board)
