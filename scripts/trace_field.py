# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2,<3", "scipy>=1.14,<2", "shapely>=2.1,<3", "scikit-rf==2.3.0"]
# ///
"""Run uv run scripts/trace_field.py. Scope and sources: docs/six-layer-study/trace-field.md."""

import argparse
import json
from dataclasses import dataclass, replace
from hashlib import sha256
from math import ceil, isfinite, log1p, sqrt
from pathlib import Path

import numpy as np
import shapely as sh
import skrf
from amplifier_returns import polygons
from radio_budget import track_impedance
from scipy.constants import c, epsilon_0
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.special import ellipk


@dataclass(frozen=True)
class Section:
    """Dimensions in mm. A specified pitch selects odd-mode differential excitation."""

    width: float
    pitch: float | None = None
    side: float | None = 0.300  # outer edge to grounded coplanar pour, None removes pour
    height: float = 0.1195  # dielectric to reference
    dk: float = 4.45
    copper: float = 0.035
    mask: float = 0.010
    mask_dk: float = 3.6  # trial material assumption

    def __post_init__(self):
        dims = (self.width, self.height, self.dk, self.copper, self.mask_dk)
        if not all(isfinite(x) and x > 0 for x in dims):
            raise ValueError("Expected finite positive dimensions and dielectric constants")
        if not 0 <= self.mask < self.copper:
            raise ValueError("Review the coating geometry")
        if self.pitch is not None and not self.width + 2 * self.mask < self.pitch < np.inf:
            raise ValueError("Differential traces or mask regions overlap")
        if self.side is not None and not 2 * self.mask < self.side < np.inf:
            raise ValueError("Side gap is too small for this coating model")


RF = Section(0.186)
USB = Section(0.197, pitch=0.450)


def mesh(edges, refinement):
    """Place nodes at every interface, grading away from copper and mask corners.

    The final interval extends into the far field. Other intervals are mirrored.
    Doubling the resolution halves maximum growth and quarters the first cell.
    """
    grading = 1 / refinement
    first = 0.025 * grading**2
    nodes = [edges[0]]
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        outer = i == len(edges) - 2
        span = (b - a) if outer else (b - a) / 2
        cells = ceil(log1p(span * grading / first) / log1p(grading))
        ratio = np.geomspace(1, 1 + span * grading / first, cells + 1)
        offsets = (ratio - 1) * first / grading
        nodes.extend(a + offsets[1:])
        if not outer:
            nodes.extend(b - offsets[-2::-1])
    return np.array(nodes)


def capacitance(x, y, relative, signal, ground):
    """Capacitance per length from the energy at 1 V. All open boundaries insulate.

    Split each rectangular cell into two linear triangles. Its diagonal has zero
    stiffness weight. Each pair of parallel edges carries half the cell coupling.
    The grid aligns with every medium boundary. Only coordinate ratios occur.
    """
    if np.any(signal & ground) or not np.any(signal) or not np.any(ground):
        raise ValueError("Degenerate conductor boundary")
    dx, dy = np.diff(x)[None, :], np.diff(y)[:, None]
    nodes = np.arange(len(x) * len(y)).reshape(len(y), len(x))
    a, b, d, e = nodes[:-1, :-1], nodes[:-1, 1:], nodes[1:, :-1], nodes[1:, 1:]
    start = np.array([a, d, a, b]).ravel()
    end = np.array([b, e, d, e]).ravel()
    weights = (np.array([dy / dx, dy / dx, dx / dy, dx / dy]) * relative / 2).ravel()
    laplace = coo_matrix(
        (
            np.r_[weights, weights, -weights, -weights],
            (np.r_[start, end, start, end], np.r_[start, end, end, start]),
        ),
        shape=(nodes.size, nodes.size),
    ).tocsr()
    free = ~(signal | ground).ravel()
    volts = signal.ravel().astype(float)
    volts[free] = spsolve(laplace[free][:, free], -(laplace @ volts)[free])
    if not np.all((-1e-8 <= volts) & (volts <= 1 + 1e-8)):
        raise ValueError("Invalid potential")
    return epsilon_0 * np.sum(weights * (volts[start] - volts[end]) ** 2)


def impedance(section, *, refinement=5, far=5):
    """Lossless quasi-TEM estimate. The model spans the right half of the cross section."""
    s = section
    left = (s.pitch - s.width) / 2 if s.pitch else 0
    right = left + s.width if s.pitch else s.width / 2
    top = s.height + s.copper
    edges = {0, left, max(left - s.mask, 0), right, right + s.mask}
    if s.side is not None:
        edges.update((right + s.side - s.mask, right + s.side))
    x = mesh(sorted(edges) + [max(edges) + far], refinement)
    y = mesh(
        sorted({0, s.height, s.height + s.mask, top, top + s.mask, top + s.mask + far}), refinement
    )
    xx, yy = np.meshgrid(x, y)
    copper = (yy >= s.height - 1e-9) & (yy <= top + 1e-9)
    signal = copper & (xx >= left - 1e-9) & (xx <= right + 1e-9)
    ground = yy == 0
    if s.pitch:
        ground |= xx == 0  # virtual ground halfway between equal and opposite excitations
    if s.side is not None:
        ground |= copper & (xx >= right + s.side - 1e-9)
    cx, cy = np.meshgrid((x[:-1] + x[1:]) / 2, (y[:-1] + y[1:]) / 2)
    coating = (cx >= left - s.mask) & (cx <= right + s.mask)
    if s.side is not None:
        coating |= cx >= right + s.side - s.mask
    coating = (cy <= s.height + s.mask) | (coating & (cy <= top + s.mask))
    relative = np.where(cy < s.height, s.dk, np.where(coating, s.mask_dk, 1))
    # In single-ended mode double the energy to restore the other half of the line.
    # For the odd pair the half-model already returns capacitance per conductor.
    vacuum = capacitance(x, y, 1, signal, ground)
    loaded = capacitance(x, y, relative, signal, ground)
    return (2 if s.pitch else 0.5) / (c * sqrt(vacuum * loaded))


def controls():
    # Uniform dielectric between wide parallel plates. Insulating sides remove fringing.
    x, y = np.linspace(0, 2, 50), np.linspace(0, 0.4, 23)
    _, yy = np.meshgrid(x, y)
    cap = capacitance(x, y, 4.45, yy == 0.4, yy == 0)
    ref = epsilon_0 * 4.45 * 2 / 0.4
    np.testing.assert_allclose(cap, ref, rtol=1e-10)
    print(f"Parallel plates, pF/m: numerical {cap * 1e12:.5f}, analytic {ref * 1e12:.5f}")

    # Midpoint interface tests the series capacitance of unlike dielectrics.
    cap = capacitance(x, y, np.where(yy[:-1, :-1] < 0.20, 4.45, 1), yy == 0.4, yy == 0)
    ref = epsilon_0 * 2 / (0.2 / 4.45 + 0.2)
    np.testing.assert_allclose(cap, ref, rtol=1e-10)
    print(f"Layered plates, pF/m: numerical {cap * 1e12:.5f}, analytic {ref * 1e12:.5f}")

    # Homogeneous unbacked CPW, zero thickness. Solve one quadrant, reflecting
    # across the line center and the slot surface. Elliptic integral takes m=k^2.
    a, b = 0.10, 0.40
    x, y = mesh([0, a, b, 10], 10), mesh([0, 10], 10)
    xx, yy = np.meshgrid(x, y)
    cap = 4 * capacitance(x, y, 1, (yy == 0) & (xx <= a + 1e-9), (yy == 0) & (xx >= b - 1e-9))
    m = (a / b) ** 2
    ref = 4 * epsilon_0 * ellipk(m) / ellipk(1 - m)
    np.testing.assert_allclose(cap, ref, rtol=0.01)
    print(f"Unbacked CPW, pF/m: numerical {cap * 1e12:.5f}, analytic {ref * 1e12:.5f}")

    # Complementary coplanar strips in air. Reflect y, hold the odd plane
    # x=0 at zero, and double odd-mode impedance for the pair.
    strip = (yy == 0) & (xx >= a - 1e-9) & (xx <= b + 1e-9)
    odd_cap = 2 * capacitance(x, y, 1, strip, xx == 0)
    z_diff = 2 / (c * odd_cap)
    expected = ellipk(m) / (ellipk(1 - m) * c * epsilon_0)
    np.testing.assert_allclose(z_diff, expected, rtol=0.01)
    print(f"Unbacked pair, ohm: numerical {z_diff:.5f}, analytic {expected:.5f}")


def unmasked_modes(s, modes):
    """Independent RF check by matching harmonic fields at the top and bottom of a slot.

    Split the unmasked single-ended half-domain into a grounded substrate, a gap
    between copper sidewalls and an upper air region. At each end of the gap set
    the unknown potential to a linear ramp from 1 to 0 plus a sine expansion.
    Project the interface potentials onto cosine modes in the outer regions.
    """
    if s.side is None or s.pitch is not None or s.mask:
        raise ValueError("Mode check requires an unmasked single line with coplanar ground")
    a, gap, h, t = s.width / 2, s.side, s.height, s.copper
    b = a + gap
    length = b + 5
    k = np.arange(1 + int(6 * modes * length / gap)) * np.pi / length
    index = np.arange(1, modes + 1)
    q = index * np.pi / gap

    # Integrals against cos(k x). The baseline is 1 up to a, (b-x)/gap from
    # a to b and zero thereafter. Sine terms vanish outside the gap.
    baseline = np.empty_like(k)
    baseline[0] = a + gap / 2
    baseline[1:] = (np.cos(k[1:] * a) - np.cos(k[1:] * b)) / (gap * k[1:] ** 2)
    z = k[:, None]
    sines = np.broadcast_to(-gap * np.sin(q * a) / 2, (k.size, modes)).copy()
    np.divide(
        (np.cos(z * a) - (-1) ** index * np.cos(z * b)) * q,
        q**2 - z**2,
        out=sines,
        where=abs(z - q) > 1e-8,  # use the exact coincident-mode limit otherwise
    )
    project = np.column_stack((baseline, sines)) * sqrt(2 / length)
    project[0] /= sqrt(2)

    # Modal normal derivatives from the exact vertical Laplace solutions.
    # The reference at depth h gives k*coth(kh), free space above gives k.
    lower = k.copy()
    lower[0] = 1 / h
    lower[1:] /= np.tanh(k[1:] * h)
    substrate = project.T @ (lower[:, None] * project)
    air = project.T @ (k[:, None] * project)
    end = np.diag(q * gap / 2 / np.tanh(q * t))
    mutual = np.diag(-q * gap / 2 / np.sinh(q * t))

    def cap(dk):
        # Minimize the quadratic energy in both sets of sine coefficients.
        matrix = np.block([[dk * substrate[1:, 1:] + end, mutual], [mutual, air[1:, 1:] + end]])
        cross = np.r_[dk * substrate[0, 1:], air[0, 1:]]
        fixed = dk * substrate[0, 0] + air[0, 0] + t / gap
        return 2 * epsilon_0 * (fixed - cross @ np.linalg.solve(matrix, cross))

    return 1 / (c * sqrt(cap(1) * cap(s.dk)))


def compare_unmasked(name, s):
    """Compare finite thickness approximations before mask, using quasi-static zl_eff."""
    parameters = dict(
        frequency=skrf.Frequency(100, 100, 1, "MHz"),
        w=s.width * 1e-3,
        h=s.height * 1e-3,
        t=s.copper * 1e-3,
        ep_r=s.dk,
        diel="frequencyinvariant",
    )
    microstrip = skrf.media.MLine(**parameters, model="hammerstadjensen")
    cpw = skrf.media.CPW(**parameters, s=s.side * 1e-3, has_metal_backside=True)
    estimate = track_impedance(s.width, s.side, s.height, s.dk, s.copper)
    bare = impedance(replace(s, mask_dk=1, side=None), refinement=8)
    backed = impedance(replace(s, mask_dk=1), refinement=8)
    np.testing.assert_allclose(bare, microstrip.zl_eff.real, rtol=0.01)
    spectral = [unmasked_modes(replace(s, mask=0), n) for n in (32, 64, 128)]
    np.testing.assert_allclose(spectral[-1], spectral[-2], rtol=0, atol=0.05)
    np.testing.assert_allclose(spectral[-1], backed, rtol=0, atol=0.05)
    print(f"{name} microstrip: FEM {bare:.2f}, scikit-rf {microstrip.zl_eff.real:.2f} Ω")
    print(
        f"{name} grounded CPW, 32/64/128 slot modes: {' / '.join(f'{z:.3f}' for z in spectral)} Ω"
    )
    print(
        f"{name} grounded CPW: FEM {backed:.2f}, scikit-rf {cpw.zl_eff.real:.2f}, "
        f"radio_budget.py {estimate:.2f} Ω"
    )


def inspect(geometry, board):
    """Sample the longest antenna, IF1, IF2 and paired USB straight sections."""
    data = json.loads(geometry.read_text())
    if data["board_sha256"] != sha256(board.read_bytes()).hexdigest():
        raise ValueError("Geometry is stale. Re-extract the supplied KiCad board.")
    ground = [polygons(data["planes"]["F.Cu"])]
    slots = []
    centerlines = {}
    single = ("ANT", "ANT2", "ANT3", "IF1", "IF2")
    for name, a, b, width in data["tracks"]:
        line = sh.LineString([a, b])
        if name == "GND":
            ground.append(line.buffer(width / 2))
        elif name in (*single, "USB_DM_C", "USB_DP_C"):
            if name not in centerlines or line.length > centerlines[name][0].length:
                centerlines[name] = line, width
    for name, pt, diameter, drill in data["vias"]:
        if name == "GND":
            ground.append(sh.Point(pt).buffer(diameter / 2))
        slots.append(sh.Point(pt).buffer(drill / 2))
    lands = []
    for _, net, _, poly in data["pads"]:
        if net == "GND":
            ground.append(polygons(poly))
        elif net in centerlines:
            lands.append(polygons(poly))
    drills = sh.union_all(slots)
    top = sh.union_all(ground).difference(drills)
    inner = polygons(data["planes"]["In1.Cu"]).difference(drills)
    pads = sh.union_all(lands)
    print(f"Signal sections from {geometry}, board SHA-256 {data['board_sha256']}")
    for name in (*single, "USB_DP_C"):
        line, width = centerlines[name]
        half = width / 2
        if name == "USB_DP_C":
            other, second = centerlines["USB_DM_C"]
            lo, y1, hi, y2 = line.bounds
            bot, y3, end, y4 = other.bounds
            pitch = abs(y3 - y1)
            if y1 != y2 or y3 != y4 or width != second or abs(pitch - USB.pitch) > 2e-6:
                raise ValueError("Review the current differential pair geometry")
            if max(lo, bot) >= min(hi, end):
                raise ValueError("The two USB runs have no common span")
            half = (width + pitch) / 2
            y = (y1 + y3) / 2
            line = sh.LineString([(max(lo, bot), y), (min(hi, end), y)])
        direction = np.diff(np.array(line.coords), axis=0)[0] / line.length
        normal = np.array([-direction[1], direction[0]])
        n = ceil(line.length / 0.025)
        clearances = []
        deviations = []
        for i in range(n):
            xy = np.array(line.coords[0]) + direction * (i + 0.5) * line.length / n
            if pads.intersects(sh.LineString([xy - normal * half, xy + normal * half])):
                continue
            gap = []
            for sign in (-1, 1):
                edge = xy + sign * normal * half
                ray = sh.LineString([edge, edge + sign * normal * 1.5])
                copper = top.intersection(ray)
                gap.append(np.inf if copper.is_empty else sh.Point(edge).distance(copper))
            clearances.append(gap)
            if max(abs(v - 0.300) for v in gap) > 0.010:
                deviations.append(i)
        both = len(clearances) - len(deviations)
        minimum = np.min(clearances)
        ref = line.buffer(half, cap_style="flat").difference(inner).area
        print(
            f"{name} width {width:g} mm over {line.length:.3f} mm, minimum "
            f"{minimum:.3f} mm, both near 0.300 at {both}/{len(clearances)} samples,"
            f" In1 missing {ref:.6f} mm²"
        )
        for run in np.split(deviations, np.flatnonzero(np.diff(deviations) > 1) + 1):
            if run.size:
                start, end = [
                    line.interpolate((i + 0.5) / n, normalized=True) for i in run[[0, -1]]
                ]
                print(
                    f"  Check ground beside ({start.x:.3f}, {start.y:.3f})"
                    f" to ({end.x:.3f}, {end.y:.3f})"
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geometry", type=Path)
    parser.add_argument("--board", type=Path)
    args = parser.parse_args()
    if args.geometry or args.board:
        if not (args.geometry and args.board):
            parser.error("--geometry and --board are needed together")
        return inspect(args.geometry, args.board)
    controls()
    print("Ohms at fixed 0.450 mm pair center spacing unless noted")
    print(f"{'Case':<28}   RF    USB diff")

    def row(name, rf=RF, usb=USB, **grid):
        values = [impedance(s, **grid) for s in (rf, usb)]
        print(f"{name:<28} {values[0]:6.2f} {values[1]:8.2f}")
        return values

    levels = {n: row(f"Refinement {n}", refinement=n) for n in (4, 6, 8, 10)}
    np.testing.assert_allclose(levels[8], levels[10], rtol=0, atol=0.05)
    for far in (2.5, 10):
        result = row(f"Outer extent {far} mm", refinement=8, far=far)
        np.testing.assert_allclose(levels[8], result, rtol=0, atol=0.05)
    rev_d = [replace(s, width=0.25, height=0.1855, dk=4.74) for s in (RF, USB)]
    row("Rev D widths and stack", *rev_d)
    row("Rev D without mask", *[replace(s, mask_dk=1) for s in rev_d])
    row("Rev D widths on six layers", replace(RF, width=0.25), replace(USB, width=0.25))
    for shift in (-0.01, 0.01):
        row(f"Width shift {shift:+.3f} mm", *[replace(s, width=s.width + shift) for s in (RF, USB)])
    for prop, values in {
        "side": (0.15, 0.22, 0.30, 0.50, None),
        "mask_dk": (1, 3, 4.5),
        "mask": (0.005, 0.015),
        "height": (0.1095, 0.1295),
        "dk": (4.25, 4.65),
        "copper": (0.030, 0.040),
    }.items():
        for value in values:
            row(f"{prop} {value}", *[replace(s, **{prop: value}) for s in (RF, USB)])
    for pitch in (0.40, 0.50, 1.50, 1.90):
        row(f"USB pitch {pitch} mm", usb=replace(USB, pitch=pitch))
    print("RF cross-check without mask, refinement 8")
    compare_unmasked("Rev D", rev_d[0])
    compare_unmasked("Trial", RF)


if __name__ == "__main__":
    main()
