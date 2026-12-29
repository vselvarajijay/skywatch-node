"""RF layout rules and impedance, measured from the extracted copper."""

import json
import sys
from math import hypot, sqrt

import numpy as np
import shapely as sh

from .common import ROOT, Result, digest, judge

sys.path[:0] = [str(ROOT / "scripts")]
from radio_budget import track_impedance  # noqa: E402

FEEDS = {"ANT": ("J2", 137), "ANT2": ("J3", 1105), "ANT3": ("J4", 5755)}  # highest MHz received
AIRCRAFT = (
    "ANT2_LPF",
    "AMP_IN",
    "AMP_OUT",
    "SPLIT_A",
    "SPLIT_B",
    "SAW_A",
    "SAW_B",
    "ADSB_RF",
    "UAT_RF",
)
ANTENNA_AREA = sh.box(101, 181, 119, 187)  # U40's antenna, docs/rf-audit/results.md
CONNECTORS = ("J3", "J4", "J2")
LIGHT = 299792.458  # mm times MHz


def fills(outlines):
    return sh.union_all([sh.Polygon(p).buffer(0) for p in outlines])


class Copper:
    def __init__(self, data):
        self.data = data
        self._cache = {}

    def plane(self, layer, net="GND"):
        key = layer, net
        if key not in self._cache:
            polys = [p for la, n, ps in self.data["planes"] if (la, n) == key for p in ps]
            self._cache[key] = fills(polys)
        return self._cache[key]

    def ground(self, layer):
        """Poured ground with the ground tracks and pads that join it."""
        tracks = [t.buffer(w / 2) for la, t, w in self.tracks("GND") if la == layer]
        return sh.union_all([self.plane(layer), *tracks, *(s for *_, s in self.pads("GND", layer))])

    def tracks(self, net):
        return [
            (la, sh.LineString([a, b]), w) for la, n, a, b, w in self.data["tracks"] if n == net
        ]

    def pads(self, net=None, layer="F.Cu"):
        return [
            (name, tuple(at), fills(ps))
            for la, n, name, at, ps in self.data["pads"]
            if la == layer and (net is None or n == net)
        ]

    def vias(self, net):
        return [(tuple(p), d) for n, p, d, _ in self.data["vias"] if n == net]

    def dielectric(self):
        """Height, permittivity, loss and copper thickness under F.Cu."""
        stack = self.data["stackup"]
        i = next(k for k, layer in enumerate(stack) if layer[0] == "F.Cu")
        if stack[i + 2][0] != "In1.Cu":
            raise ValueError("Expected one dielectric between F.Cu and In1.Cu")
        _, _, height, dk, loss = stack[i + 1]
        if None in (height, dk, loss):
            raise ValueError("The stackup lacks a thickness, permittivity or loss")
        return height, dk, loss, stack[i][2]


def in_any_order(items):
    """KiCad saves the same copper in a different order each time a board is generated."""
    return sorted(items, key=json.dumps)


def structure_hash(data, name):
    """What a cached simulation depends on. Any change here makes its results STALE."""
    copper = Copper(data)
    stack = data["stackup"]
    if name == "antennas":
        parts = {r: data["parts"][r][:3] for r in (*CONNECTORS, "U40") if r in data["parts"]}
        ground = [
            [la, *(round(v, 1) for v in (*copper.plane(la).bounds, copper.plane(la).area / 50))]
            for la in ("In1.Cu", "In2.Cu")
        ]
        return digest([stack, data["bounds"], parts, ground])
    if name == "all_copper":
        lists = (in_any_order(data[k]) for k in ("tracks", "vias", "pads", "planes"))
        return digest([stack, data["bounds"], *lists])
    box = sh.union_all([t.buffer(w / 2) for _, t, w in copper.tracks(name)]).buffer(2).envelope
    near = [t for t in data["tracks"] if sh.LineString(t[2:4]).intersects(box)]
    vias = [v for v in data["vias"] if sh.Point(v[1]).intersects(box)]
    pads = [p[:4] for p in data["pads"] if sh.Point(p[3]).intersects(box)]
    ground = [
        sorted([round(v, 3) for v in p] for p in sh.get_coordinates(copper.plane(la) & box))
        for la in ("F.Cu", "In1.Cu")
    ]
    return digest([stack, *map(in_any_order, (near, vias, pads)), ground])


def samples(copper, net, step=0.1):
    """Yield (point, unit direction, width) along the net's F.Cu tracks, away from its pads."""
    pads = sh.union_all([shape for *_, shape in copper.pads(net)]).buffer(0.35)
    for _, line, width in copper.tracks(net):
        (ax, ay), (bx, by) = line.coords
        length = hypot(bx - ax, by - ay)
        if length < 0.6:
            continue
        ux, uy = (bx - ax) / length, (by - ay) / length
        for s in np.arange(0.2, length - 0.2, step):
            point = (ax + ux * s, ay + uy * s)
            if not pads.covers(sh.Point(point)):
                yield point, (ux, uy), width


def side_gap(ground, point, direction, width, reach=3):
    """Mean distance from the track's edges to ground copper on its own layer."""
    gaps = []
    for sign in (1, -1):
        nx, ny = -direction[1] * sign, direction[0] * sign
        ray = sh.LineString([point, (point[0] + nx * reach, point[1] + ny * reach)])
        hit = ray.intersection(ground)
        gaps.append(reach if hit.is_empty else hit.distance(sh.Point(point)) - width / 2)
    return max(sum(gaps) / 2, 0.01)


def impedance(copper, net):
    height, dk, _, thickness = copper.dielectric()
    ground = copper.ground("F.Cu")
    values = [
        track_impedance(w, min(side_gap(ground, p, d, w), 1.5), height, dk, thickness)
        for p, d, w in samples(copper, net)
    ]
    return np.array(values)


def longest_gap(line_points, vias, reach=1.5):
    """Longest stretch of the feed without a ground via beside it, on its worse side."""
    path = sh.LineString(line_points)
    worst = 0
    for sign in (1, -1):
        side = path.buffer(sign * reach, single_sided=True, cap_style="flat")
        marks = sorted(path.project(sh.Point(v)) for v in vias if side.covers(sh.Point(v)))
        marks = [0, *marks, path.length]
        worst = max(worst, max(b - a for a, b in zip(marks, marks[1:])))
    return worst


def main_path(copper, net):
    """The longest chain of the net's F.Cu tracks, starting at its connector."""
    start = next(at for name, at, _ in copper.pads(net) if name == f"{FEEDS[net][0]}.1")
    lines = [t for la, t, _ in copper.tracks(net) if la == "F.Cu"]
    links = {}
    for line in lines:
        a, b = (tuple(round(v, 3) for v in p) for p in line.coords)
        links.setdefault(a, []).append((b, line.length))
        links.setdefault(b, []).append((a, line.length))
    first = min(links, key=lambda p: hypot(p[0] - start[0], p[1] - start[1]))
    best, stack = (0, [first]), [(first, 0, [first])]
    while stack:
        node, length, path = stack.pop()
        if length > best[0]:
            best = length, path
        stack += [(n, length + d, [*path, n]) for n, d in links[node] if n not in path]
    return best[1]


def usb_impedance(copper):
    from trace_field import Section, impedance

    height, dk, _, thickness = copper.dielectric()
    a, b = (
        max((t for t in copper.tracks(n) if t[0] == "F.Cu"), key=lambda t: t[1].length)
        for n in ("USB_DP_C", "USB_DM_C")
    )
    pitch = a[1].distance(b[1])
    section = Section(a[2], pitch=pitch, side=0.3, height=height, dk=dk, copper=thickness)
    return impedance(section), a[2], pitch


def check(data, limits):
    rules, copper, results = limits["rf_layout"], Copper(data), []
    measured = "MEASURED FROM LAYOUT"

    def add(name, status, label, text, margin=None, unit="", **extra):
        results.append(Result(f"layout/{name}", "layout", status, label, text, margin, unit, extra))

    low, high = (rules["feed_impedance_ohm"][k] for k in ("min", "max"))
    for net in (*FEEDS, *AIRCRAFT):
        z = impedance(copper, net)
        if not len(z):
            add(f"impedance/{net}", "INFO", measured, f"{net} is too short to sample")
            continue
        middle, worst = np.median(z), max(z, key=lambda v: abs(v - 50))
        margin = min(middle - low, high - middle)
        text = f"{net}: {middle:.1f} ohm median, {worst:.1f} ohm at its worst point"
        add(f"impedance/{net}", judge(margin), "CALCULATED", text, margin, "ohm", z=float(middle))
        # A stretch at another width hides in the median.
        outside = (z < low) | (z > high)
        run = longest = 0
        for bad in outside:
            run = run + 0.1 if bad else 0
            longest = max(longest, run)
        wave = 10 * tenth_wave(FEEDS.get(net, (None, 1105))[1], copper.dielectric()[1])
        percent = 100 * float(np.mean(outside))
        margin = rules["feed_outside_impedance_pct"]["max"] - percent
        text = (
            f"{net}: {percent:.0f} % of the track is outside {low} to {high} ohm. "
            f"Longest stretch {longest:.1f} mm, {longest / wave:.3f} wavelengths"
        )
        add(f"uniform/{net}", judge(margin), "CALCULATED", text, margin, "%")

    z, width, pitch = usb_impedance(copper)
    rule = rules["usb_differential_ohm"]
    margin = min(z - rule["min"], rule["max"] - z)
    text = f"USB pair: {z:.1f} ohm at {width} mm wide, {pitch:.3f} mm pitch"
    add("impedance/USB", judge(margin), "CALCULATED", text, margin, "ohm")

    height, *_ = copper.dielectric()
    for net, (connector, _) in FEEDS.items():
        tracks = copper.tracks(net)
        strip = sh.union_all([t.buffer(w / 2 + height, cap_style="flat") for _, t, w in tracks])
        bare = strip.difference(copper.plane("In1.Cu"))
        percent = 100 * (1 - bare.area / strip.area)
        margin = percent - rules["feed_over_solid_in1_ground_pct"]["min"] + 1e-6
        at = "" if bare.is_empty else " Gap near ({:.2f}, {:.2f}).".format(*bare.centroid.coords[0])
        text = f"{net}: {percent:.2f} % over In1 ground.{at}"
        add(f"reference/{net}", judge(margin), measured, text, margin, "%")

        off = len(copper.vias(net)) + sum(la != "F.Cu" for la, *_ in tracks)
        margin = rules["feed_signal_vias"]["max"] - off
        add(f"vias/{net}", judge(margin), measured, f"{net}: {off} layer changes", margin, "")

        gap = longest_gap(main_path(copper, net), [p for p, _ in copper.vias("GND")])
        margin = rules["feed_ground_via_gap_mm"][connector] - gap
        text = f"{net}: longest stretch without a ground via beside it is {gap:.2f} mm"
        add(f"stitching/{net}", judge(margin), measured, text, margin, "mm")

    everything = sh.union_all(
        [
            *(sh.LineString([a, b]).buffer(w / 2) for _, _, a, b, w in data["tracks"]),
            *(sh.Point(p).buffer(d / 2) for _, p, d, _ in data["vias"]),
            *(fills(ps) for *_, ps in data["planes"]),
        ]
    )
    area = everything.intersection(ANTENNA_AREA).area
    margin = rules["antenna_keepout_overlap_mm2"]["max"] - area
    add(
        "keepout/U40", judge(margin), measured, f"U40 antenna: {area:.3f} mm2 copper", margin, "mm2"
    )

    at = {r: data["parts"][r][:2] for r in CONNECTORS}
    pairs = [("J3", "J4"), ("J4", "J2")]
    pitch = min(hypot(at[a][0] - at[b][0], at[a][1] - at[b][1]) for a, b in pairs)
    margin = round(pitch - rules["antenna_connector_pitch_mm"]["min"], 6)
    text = f"Closest antenna connectors: {pitch:.2f} mm"
    add("antenna-pitch", judge(margin), measured, text, margin, "mm")
    away = min(hypot(at[r][0] - data["parts"]["U40"][0], at[r][1] - 184) for r in CONNECTORS)
    text = f"U40's antenna to the closest antenna connector: {away:.1f} mm"
    add("antenna-spacing", "INFO", measured, text, away, "mm")
    return results


def tenth_wave(mhz, dk):
    return LIGHT / mhz / sqrt(dk) / 10
