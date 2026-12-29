"""Flat metal in one plane, in open space, by the method of moments. Lengths in mm, GHz.

Only the metal has unknowns, its current, so nothing outside it needs a mesh or walls. Finite
elements need both, and at 2.4 GHz their walls moved the weaker paths by up to 2 dB. Metal is
perfect and has no thickness, and no dielectric is included: sim_antennas.py checks what that costs.

The metal is cut into rectangles. Current is linear along its own direction and steady across it
(rooftop functions, Galerkin testing). The 1/R part over each source rectangle is exact.
"""

import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy import sparse
from scipy.interpolate import CubicSpline
from scipy.linalg import lu_factor, lu_solve

MU0, EPS0, C0 = 4e-7 * np.pi, 8.8541878128e-12, 299792458
# Gauss points each way: for 1/R between cells that are apart, for the smooth rest, and for 1/R
# between cells closer than NEAR times their longest side, where the inner integral is exact.
# The exact one subtracts nearly equal numbers, so it is kept for where it is needed.
FAR, REST, CLOSE, NEAR = 3, 2, 12, 2


def spread(fixed, size, edge, ratio=1.5):
    """Lines through every fixed point, `edge` apart beside it and at most `size` elsewhere."""
    fixed, lines = sorted(set(np.round(fixed, 9))), []
    for a, b in zip(fixed, fixed[1:]):
        half, steps = (b - a) / 2, [min(edge, (b - a) / 2)]
        while sum(steps) < half - 1e-9:
            steps.append(min(steps[-1] * ratio, size))
        side = np.r_[0, np.cumsum(steps)] * half / sum(steps)
        # Without the second middle line: rounding once left a cell of 1e-9 mm between the two,
        # which moved weak coupling by up to 1 dB
        lines += [a + side, b - side[:-1]]
    return np.unique(np.round(np.concatenate(lines), 9))


def log_sum(a, b, r):
    """log(a + r) with r = hypot(a, b), keeping its digits where a is close to -r."""
    tiny = 1e-300
    near = 2 * np.log(np.maximum(abs(b), 1e-150)) - np.log(np.maximum(r - a, tiny))
    return np.where(a >= 0, np.log(np.maximum(a + r, tiny)), near)


def static(u, v):
    """Integrals of 1/R, u/R and v/R up to one corner of a rectangle in the same plane."""
    r = np.hypot(u, v)
    a, b = log_sum(v, u, r), log_sum(u, v, r)
    return u * a + v * b, (v * r + u * u * a) / 2, (u * r + v * v * b) / 2


def between(x, y, grid, points):
    """Cubic splines along x, then y.

    Not RegularGridInterpolator: it solves its spline by iteration, and on the board's uneven
    grid it came back up to 25 dB wrong without a warning.
    """
    along = CubicSpline(x, grid, axis=0)(points[:, 0])
    return np.array([CubicSpline(y, line, axis=0)(v) for line, v in zip(along, points[:, 1])])


def inner(u0, v0, size):
    """Exact integrals of 1/R, s/R along x and s/R along y over cells that start at u0, v0."""
    u1, v1 = u0 + size[..., 0], v0 + size[..., 1]
    parts = zip(static(u1, v1), static(u0, v1), static(u1, v0), static(u0, v0))
    one, along, up = (c11 - c01 - c10 + c00 for c11, c01, c10, c00 in parts)
    return one, (along - u0 * one) / size[..., 0], (up - v0 * one) / size[..., 1]


class Metal:
    """`sheets` are (x0, y0, x1, y1). `gaps` are ports, {name: (x0, x1, y)}, cut across y."""

    def __init__(self, sheets, gaps, x, y):
        self.x, self.y, self.gaps = np.asarray(x) * 1e-3, np.asarray(y) * 1e-3, gaps
        cx, cy = (x[1:] + x[:-1]) / 2, (y[1:] + y[:-1]) / 2
        on = np.zeros((len(cx), len(cy)), bool)
        for x0, y0, x1, y1 in sheets:
            on |= ((cx > x0) & (cx < x1))[:, None] & ((cy > y0) & (cy < y1))[None]
        number = np.full(on.shape, -1)
        number[on] = np.arange(on.sum())
        self.number = number
        i, j = np.nonzero(on)
        self.low = np.c_[self.x[i], self.y[j]]
        self.size = np.c_[np.diff(self.x)[i], np.diff(self.y)[j]]
        count, first, second, self.length, self.port = len(i), [], [], [], {n: [] for n in gaps}
        for axis in (0, 1):
            ahead = np.roll(number, -1, axis)
            ahead[(-1, slice(None)) if axis == 0 else (slice(None), -1)] = -1
            for a, b in np.argwhere((number >= 0) & (ahead >= 0)):
                if axis == 1:
                    for name, (x0, x1, at) in gaps.items():
                        if x0 < cx[a] < x1 and abs(y[b + 1] - at) < 1e-6:
                            self.port[name].append(len(first))
                first.append(number[a, b])
                second.append(ahead[a, b])
                self.length.append((axis, self.size[number[a, b], 1 - axis]))
        axis, self.length = (np.array(v) for v in zip(*self.length))
        first, second, every = np.array(first), np.array(second), np.arange(len(first))
        # Current in a cell is start + slope * s, with s from 0 to 1 across it
        self.start, self.slope = [], []
        shape, ones = (count, len(first)), np.ones(len(first))
        for k in (0, 1):
            m = axis == k
            start = sparse.csr_matrix((ones[m], (second[m], every[m])), shape)
            end = sparse.csr_matrix((ones[m], (first[m], every[m])), shape)
            self.start.append(start)
            self.slope.append(end - start)
        self.spread = sum(
            sparse.diags(1 / self.size[:, k]) @ self.slope[k] for k in (0, 1)
        )  # divergence

        self.still = self.integrals()

    def integrals(self, k=None, block=200):
        """Double integrals over every pair of cells of G, s G, s' G and s s' G, times 4 pi.

        Without k it is the 1/R part, which every frequency shares. With k it is the
        smooth rest, (exp(-jkR) - 1) / R, which needs far fewer points.
        """
        p, w = np.polynomial.legendre.leggauss(FAR if k is None else REST)
        p, w = (p + 1) / 2, w / 2
        n, low, size, area = len(self.low), self.low, self.size, self.size.prod(axis=1)
        out = [np.zeros((n, n), float if k is None else complex) for _ in range(7)]

        def fill(at):
            rows = slice(at, at + block)
            for a, wa in zip(p, w):
                for b, wb in zip(p, w):
                    here = low[rows] + size[rows] * (a, b)
                    u0, v0 = ((low[None, :, c] - here[:, None, c]) for c in (0, 1))
                    one, sx, sy = 0, 0, 0
                    for c, wc in zip(p, w):
                        for d, wd in zip(p, w):
                            r = np.hypot(u0 + c * size[:, 0], v0 + d * size[:, 1])
                            if k is None:
                                rest = wc * wd * area / np.maximum(r, 1e-9)
                            else:
                                rest = np.exp(-0.5j * k * r) * np.sinc(k * r / 2 / np.pi)
                                rest = rest * (-1j * k * wc * wd * area)
                            one, sx, sy = one + rest, sx + c * rest, sy + d * rest
                    weight = (wa * wb * area[rows])[:, None]
                    for m, value in enumerate((one, a * one, sx, a * sx, b * one, sy, b * sy)):
                        out[m][rows] += weight * value

        def near(at):
            """Again for cells close to each other, with the inner integral exact."""
            rows = np.arange(at, min(at + 50, n))
            space = np.maximum(
                low[rows, None] - low - size, low - low[rows, None] - size[rows, None]
            )
            space = np.hypot(*np.moveaxis(np.maximum(space, 0), -1, 0))
            long = np.maximum(size.max(axis=1), size[rows].max(axis=1)[:, None])
            i, j = np.nonzero(space < NEAR * long)
            i, found = rows[i], np.zeros((7, len(i)))
            q, wq = np.polynomial.legendre.leggauss(CLOSE)
            q, wq = (q + 1) / 2, wq / 2
            for a, wa in zip(q, wq):
                for b, wb in zip(q, wq):
                    u0, v0 = (low[j] - low[i] - size[i] * (a, b)).T
                    one, sx, sy = inner(u0, v0, size[j])
                    found += wa * wb * np.array((one, a * one, sx, a * sx, b * one, sy, b * sy))
            for m in range(7):
                out[m][i, j] = found[m] * area[i]

        # numpy lets go of Python's lock, so threads really run side by side
        with ThreadPoolExecutor(int(os.environ.get("AUDIT_THREADS", "4"))) as pool:
            list(pool.map(fill, range(0, n, block)))
            if k is None:
                list(pool.map(near, range(0, n, 50)))
        return out

    def solve(self, ghz):
        """Port admittances, and the edge currents for 1 V on each port, across very thin gaps."""
        w = 2e9 * np.pi * ghz
        pairs = self.integrals(w / C0)
        for pair, still in zip(pairs, self.still):
            pair += still
            pair /= 4 * np.pi

        # Every array here takes gigabytes on the board, so each goes as soon as it is used
        def even(m, other):
            return (m + other.T) / 2

        def product(left, middle, right):
            return left.T @ (right.T @ middle.T).T

        one = pairs.pop(0)
        one = even(one, one)
        z = product(self.spread, one, self.spread)
        z /= 1j * w * EPS0
        for start, slope in zip(self.start, self.slope):
            sa, sb, ss = (pairs.pop(0) for _ in range(3))
            part = product(slope, even(sa, sb), start)
            del sa, sb
            part = part + part.T
            part += product(start, one, start)
            part += product(slope, even(ss, ss), slope)
            part *= 1j * w * MU0
            z += part
            del ss, part
        del one
        drive = np.zeros((len(self.length), len(self.gaps)))
        for i, (name, edges) in enumerate(self.port.items()):
            if not edges:
                raise ValueError(f"No metal crosses port {name}")
            drive[edges, i] = self.length[edges]
        current = lu_solve(lu_factor(z.T, overwrite_a=True), drive)  # z is symmetric
        return drive.T @ current, current

    def surface(self, points, axis, current, ghz):
        """At points on the ground sheet, per port: current along `axis`, A/m, and charge, C/m2.

        The metal lies in one plane, so half of each belongs to its top. H beside the top is
        half the current, and E out of it is half the charge over EPS0.
        """
        middle = (self.start[axis] + self.slope[axis] / 2) @ current
        values = np.concatenate([middle, self.spread @ current * 1j / (2e9 * np.pi * ghz)], axis=1)
        rows = (self.number >= 0).all(axis=0)  # the ground sheet, which is as wide as the grid
        x, y = ((v[1:] + v[:-1]) / 2 for v in (self.x, self.y))
        found = between(x, y[rows], values[self.number[:, rows]], np.asarray(points) * 1e-3)
        return np.split(found, 2, axis=1)


def s_matrix(y, ohms=50):
    one = np.eye(len(y))
    return np.linalg.solve(one + y * ohms, one - y * ohms)
