# /// script
# requires-python = ">=3.11"
# dependencies = ["shapely>=2.1,<3"]
# ///
"""Extract J3 launch and ANT2/C5_EN coupons from a KiCad amplifier geometry dump."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

import shapely as sh
from shapely.affinity import translate

CUT = sh.box(106.6, 104.30, 110.56, 111.40)
LAUNCH = sh.box(106.5, 93.5, 116.6, 100.17)
X = 108.2
NETS = ("GND", "ANT2", "C5_EN")


def stack(board):
    # Recognize only the generator's surface stack. Fail on changed layer order or types.
    match = re.search(
        r'\(layer "F\.Cu" \(type "copper"\) \(thickness ([\d.]+)\) \) '
        r'\(layer "dielectric 1" \(type "prepreg"\) \(thickness ([\d.]+)\) '
        r'\(material "FR4"\) \(epsilon_r ([\d.]+)\) \(loss_tangent ([\d.]+)\) \) '
        r'\(layer "In1\.Cu" \(type "copper"\)',
        " ".join(board.split()),
    )
    if not match:
        raise ValueError("Unknown F.Cu to In1.Cu stack")
    thickness, height, dk, loss = map(float, match.groups())
    return height, dk, thickness, loss


def copper(outlines):
    return sh.union_all([sh.Polygon(poly).buffer(0) for poly in outlines])


def extract(data, launch):
    cut = LAUNCH if launch else CUT
    y0, y1 = cut.bounds[1::2]
    nets = NETS[:2] if launch else NETS
    if cut.difference(copper(data["planes"]["In1.Cu"])).area > 1e-8:
        raise ValueError("Nonuniform reference. Review layer stack before simulation.")
    shapes = {name: [] for name in nets}
    shapes["GND"].append(copper(data["planes"]["F.Cu"]))
    widths = {}
    for name, start, end, width in data["tracks"]:
        route = sh.LineString([start, end])
        if not cut.intersects(route.buffer(width / 2)):
            continue
        if name not in shapes:
            raise ValueError(f"Unexpected trace {name} in region")
        shapes[name].append(route.buffer(width / 2))
        if name in nets[1:] and route.intersects(sh.LineString([(106, y1), (117, y1)])):
            if name in widths or start[0] != end[0]:
                raise ValueError("Review changed trace centerlines")
            widths[name] = (start[0] - X, width)
    if abs(widths["ANT2"][0]) > 1e-6 or (not launch and abs(widths["C5_EN"][0] - 2.15) > 1e-6):
        raise ValueError("Port centerline mismatch")
    for key, name, _, outlines in data["pads"]:
        pad = copper(outlines)
        if cut.intersects(pad):
            if name not in shapes:
                raise ValueError(f"Unexpected pad {key} in region")
            shapes[name].append(pad)
            if launch and key == "J3.1":
                edge = pad.intersection(sh.LineString([(106, y0), (117, y0)]))
                if edge.geom_type != "LineString" or name != "ANT2" or edge.length < 0.5:
                    raise ValueError("Revisit the J3 port")
                left, _, right, _ = edge.bounds
                widths["J3"] = ((left + right) / 2 - X, right - left)
    vias = []
    for name, pos, land, drill in data["vias"]:
        center = sh.Point(pos)
        if center.distance(cut) <= land / 2:
            if name != "GND":
                raise ValueError("Unexpected via in region")
            shapes[name].append(center.buffer(land / 2))
            if cut.contains(center):
                vias.append([pos[0] - X, pos[1] - y0, drill / 2])
    # Each band of metal uses a single outer contour with optional air holes.
    contours = []
    final = []
    for name, paths in shapes.items():
        metal = sh.union_all(paths).intersection(cut)
        if name != "GND" and metal.geom_type != "Polygon":
            raise ValueError(f"Review split metal at {name}")
        final.append(metal)
        for layer in sh.get_parts(translate(metal, -X, -y0)):
            if layer.geom_type != "Polygon" or (
                name == "GND" and not any(layer.covers(sh.Point(v[:2])) for v in vias)
            ):
                raise ValueError(f"Unreferenced or degenerate metal at {name}")
            for index, ring in enumerate([layer.exterior, *layer.interiors]):
                contours.append((int(index > 0), list(ring.coords)[:-1]))
    if any(a.distance(b) < 0.1 for i, a in enumerate(final) for b in final[i + 1 :]):
        raise ValueError("Too close for this simulation mesh")
    ports = ("J3", "ANT2") if launch else NETS[1:]
    return [widths[p] for p in ports], contours, sorted(vias), round(y1 - y0, 6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=["control", "trial"])
    parser.add_argument("board", type=Path)
    parser.add_argument("geometry", type=Path)
    parser.add_argument("--out", type=Path, default=Path("build/em-trial"))
    args = parser.parse_args()
    data = json.loads(args.geometry.read_text())
    board = args.board.read_bytes()
    if data["board_sha256"] != sha256(board).hexdigest():
        raise ValueError("Copper export does not match this board")
    surface = stack(board.decode())
    args.out.mkdir(exist_ok=True, parents=True)
    for launch in [False, True]:
        model = args.model + ("launch" if launch else "")
        widths, contours, vias, length = extract(data, launch)
        print(model, data["board_sha256"], widths, "vias", len(vias))
        write_case(args.out, model, (*surface, length), widths, contours, vias)


def write_case(out, model, dims, widths, contours, vias):
    with (out / f"{model}-stack.txt").open("w") as output:
        print(*dims, file=output)
    with (out / f"{model}-ports.txt").open("w") as output:
        for port in widths:
            print(*port, file=output)
    with (out / f"{model}-shapes.txt").open("w") as output:
        for i, (air, ring) in enumerate(contours, 1):
            for x, y in ring:
                print(i, air, f"{x:.7f}", f"{y:.7f}", file=output)
    with (out / f"{model}-vias.txt").open("w") as output:
        for via in vias:
            print(*via, file=output)


if __name__ == "__main__":
    main()
