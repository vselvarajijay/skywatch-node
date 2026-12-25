"""The file for the Bambu Lab A1 must hold the same shapes as the two STL files."""

import struct
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest

CASE = Path(__file__).resolve().parents[1] / "hardware/case"
CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"


def outline(triangles):
    """Where the corners of all triangles are, seen from the middle of the shape."""
    corners = [corner for triangle in triangles for corner in triangle]
    middle = [(min(axis) + max(axis)) / 2 for axis in zip(*corners, strict=True)]
    return sorted(tuple(a - b for a, b in zip(c, middle, strict=True)) for c in corners)


def stl_triangles(file):
    data = file.read_bytes()
    count = struct.unpack_from("<I", data, 80)[0]
    for i in range(count):
        numbers = struct.unpack_from("<9f", data, 84 + 50 * i + 12)
        yield numbers[:3], numbers[3:6], numbers[6:]


def plate_triangles(archive, name):
    mesh = ElementTree.fromstring(archive.read(name)).find(f".//{CORE}mesh")
    points = [tuple(float(v.get(a)) for a in "xyz") for v in mesh.iter(f"{CORE}vertex")]
    for triangle in mesh.iter(f"{CORE}triangle"):
        yield tuple(points[int(triangle.get(corner))] for corner in ("v1", "v2", "v3"))


@pytest.mark.parametrize(("number", "part"), [(1, "base"), (2, "lid")])
def test_plate_matches_the_case(number, part):
    with zipfile.ZipFile(CASE / "skywatch-case-bambu-a1.3mf") as archive:
        found = outline(plate_triangles(archive, f"3D/Objects/object_{number}.model"))
    wanted = outline(stl_triangles(CASE / f"{part}.stl"))
    assert len(found) == len(wanted), "run `make case-a1`"
    for axis in range(3):
        pairs = zip(sorted(p[axis] for p in found), sorted(p[axis] for p in wanted), strict=True)
        assert max(abs(a - b) for a, b in pairs) < 0.001, "run `make case-a1`"
