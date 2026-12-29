"""The method of moments solver against theory, symmetry and energy. Small cases, a few seconds."""

import json
from math import log10

import numpy as np
import pytest
from rfaudit import antenna_model
from rfaudit.antenna_model import ANTENNAS, metal, shapes
from rfaudit.common import AUDIT, load
from rfaudit.mom import C0, EPS0, Metal, between, s_matrix, spread, static
from rfaudit.sim_noise import pickup
from rfaudit.solvers import available, dipole_mutual

GHZ = 2.44
WAVE = C0 / GHZ / 1e6


def dipoles(distance, offset=0.0):
    half, sheets, lines = WAVE / 4 * 0.95, [], []
    for x in (0, distance):
        sheets.append((x - 0.2 + offset, -half, x + 0.2 + offset, half))
        lines.append(spread([sheets[-1][0], sheets[-1][2]], 0.2, 0.2))
    gaps = {name: (box[0], box[2], 0) for name, box in zip("ab", sheets)}
    return Metal(sheets, gaps, np.concatenate(lines), spread([-half, 0, half], 6, 0.75))


def test_two_dipoles_match_theory():
    y, _ = dipoles(WAVE / 2).solve(GHZ)
    z11, z21 = 73.1 + 42.5j, dipole_mutual(0.5)
    theory = available(np.array([[z11, z21], [z21, z11]]))
    assert 10 * log10(available(np.linalg.inv(y))) == pytest.approx(10 * log10(theory), abs=0.05)


def test_energy_symmetry_and_position():
    y, _ = dipoles(WAVE / 3).solve(GHZ)
    assert np.allclose(y, y.T, rtol=1e-9)
    assert (abs(s_matrix(y)) ** 2).sum(axis=0).max() < 1  # the rest is radiated
    assert np.allclose(y, dipoles(WAVE / 3, offset=40).solve(GHZ)[0], rtol=1e-6)


def test_exact_integrals_match_a_sum_of_points():
    def corners(u0, v0, u1, v1):
        parts = zip(static(u1, v1), static(u0, v1), static(u1, v0), static(u0, v0))
        return [a - b - c + d for a, b, c, d in parts]

    p, w = np.polynomial.legendre.leggauss(40)
    u, v = np.meshgrid(1.5 + p / 2, -3 + p, indexing="ij")
    r, weight = np.hypot(u, v), np.outer(w, w) / 2
    wanted = [(weight * f / r).sum() for f in (1, u, v)]
    assert corners(1.0, -4.0, 2.0, -2.0) == pytest.approx(wanted, rel=1e-9)


def test_surface_current_and_charge_between_cells():
    """A smooth current of known shape, sampled between the cells. Charge is tiny in C/m2."""
    x, y, size = spread([0, 40], 4, 1), spread([0, 60], 4, 1), 1e-3
    sheet = Metal([(0, 0, 40, 60)], {}, x, y)
    current = np.zeros((len(sheet.length), 1), complex)
    across = np.argwhere(np.ones((len(x) - 2, len(y) - 1)))  # edges between neighbors along x
    current[: len(across), 0] = np.sin(np.pi * x[across[:, 0] + 1] / 40) * size
    points = [(13.7, 21.3), (25.1, 40.2)]
    along, charge = sheet.surface(points, 0, current, GHZ)
    at, k = np.array([p[0] for p in points]), np.pi / 40e-3
    assert along[:, 0] == pytest.approx(size * np.sin(k * at * 1e-3), rel=0.02)
    slope = size * k * np.cos(k * at * 1e-3)
    assert charge[:, 0] == pytest.approx(1j * slope / (2e9 * np.pi * GHZ), rel=0.02)


def test_interpolation_on_an_uneven_grid():
    """Cells from 0.4 to 6 mm and values of very different size, as on the board."""
    x, y = spread([0, 9, 10, 40, 41, 64], 6, 0.4), spread([0, 88], 6, 0.4)
    x, y = (x[1:] + x[:-1]) / 2, (y[1:] + y[:-1]) / 2

    def field(x, y):
        wave = np.exp(-0.05j * (x + y / 2)) * (1 + 0.3 * np.cos(x / 9))
        return np.stack([1e-2 * wave, 1e-11 * wave.conj()], axis=-1)

    points = np.array([(9.7, 40.1), (22.3, 5.5), (40.4, 70.2), (55.0, 61.7)])
    found = between(x * 1e-3, y * 1e-3, field(*np.meshgrid(x, y, indexing="ij")), points * 1e-3)
    assert np.allclose(found / field(*points.T), 1, atol=2e-3)


@pytest.mark.parametrize("mesh", antenna_model.MESHES)
def test_no_sliver_cells(geometry, monkeypatch, mesh):
    """Rounding left one of 1e-9 mm in J2's whip, and coupling moved by up to 1 dB with it."""
    grid = {}
    monkeypatch.setattr(antenna_model, "Metal", lambda *_: grid.update(x=_[2], y=_[3]))
    metal(*shapes(geometry), mesh)
    assert min(np.diff(v).min() for v in grid.values()) > antenna_model.MESHES[mesh][2] / 3


def test_a_missing_port_is_an_error():
    with pytest.raises(ValueError, match="No metal crosses port"):
        Metal(
            [(0, 0, 1, 10)], {"a": (5, 6, 5)}, spread([0, 1], 1, 0.5), spread([0, 5, 10], 2, 1)
        ).solve(1)


class Uniform:
    """A ground sheet with a steady current and charge, in place of a solved board."""

    def surface(self, points, axis, current, ghz):
        ones = np.ones((len(points), 1))
        return ones * current[0], ones * current[1]


@pytest.mark.parametrize("box", [(0, 0, 2, 0.3), (0, 0, 0.3, 2)])
def test_pickup_of_a_short_trace(box):
    """Far shorter than a wave: the outside voltage appears behind the trace's capacitance."""
    ghz, height, dk, charge = 0.1, 0.1855, 4.74, 1e-9
    y = np.zeros((1, 1))
    small = pickup(Uniform(), (y, (0, charge)), ghz, box, height, dk)[0] / 2
    longer = pickup(
        Uniform(), (y, (0, charge)), ghz, (0, 0, *(2 * v for v in box[2:])), height, dk
    )[0]
    assert abs(small) > 0
    assert abs(longer / 2 / small) > 1.8
    volts = height * 1e-3 * charge / 2 / EPS0 / dk
    farads = abs(small) / volts / 50 / (2e9 * np.pi * ghz)
    assert 0.15e-12 < farads < 0.35e-12  # about 0.11 pF/mm for a 50 ohm line


def test_board_has_every_antenna(geometry):
    ground, wires, gaps = shapes(geometry)
    assert tuple(gaps) == ANTENNAS
    for name in ("J2", "J3", "J4"):
        a, b, c, d = gaps[name]
        assert (a + c) / 2 == pytest.approx(geometry["parts"][name][0]) and d == ground[1]


def test_model_covers_the_fr4_that_is_left_out():
    results = json.loads((AUDIT / "results/coupling.json").read_text())["results"]
    changes = [r["data"]["change_db"] for r in results if "/fr4/" in r["id"]]
    assert changes and max(changes) <= load("model.yaml")["simulated_coupling_error_db"]["assume"]
