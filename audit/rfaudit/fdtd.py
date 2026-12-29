"""Small helpers around openEMS. All lengths in mm, all frequencies in Hz."""

import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from CSXCAD import ContinuousStructure
from openEMS import openEMS

THREADS = int(os.environ.get("AUDIT_THREADS", "4"))


@contextmanager
def quiet(path):
    """openEMS writes to the process's own output. Send that to a file."""
    keep = os.dup(1)
    with open(path, "w") as log:
        os.dup2(log.fileno(), 1)
        try:
            yield
        finally:
            os.dup2(keep, 1)
            os.close(keep)


class Case:
    def __init__(self, f0, fc, boundary="PML_8", end=1e-4, steps=400_000):
        self.fdtd = openEMS(NrTS=steps, EndCriteria=end)
        self.fdtd.SetGaussExcite(f0, fc)
        walls = [boundary] * 6 if isinstance(boundary, str) else boundary
        self.fdtd.SetBoundaryCond(walls)
        self.csx = ContinuousStructure()
        self.fdtd.SetCSX(self.csx)
        self.grid = self.csx.GetGrid()
        self.grid.SetDeltaUnit(1e-3)
        self.metal = self.csx.AddMetal("copper")
        self.ports, self.steps = [], steps

    def mesh(self, **axes):
        for axis, lines in axes.items():
            self.grid.AddLine(axis, np.unique(np.round(lines, 6)))

    @property
    def cells(self):
        return int(np.prod([len(self.grid.GetLines(a)) for a in "xyz"]))

    def port(self, start, stop, axis, excite, ohms=50):
        n = len(self.ports) + 1
        self.ports.append(
            self.fdtd.AddLumpedPort(n, ohms, start, stop, axis, 1.0 if excite else 0, priority=50)
        )

    def run(self, freq, reference=50):
        """Return S[:, driven port] at each frequency. Raise if the energy did not decay.

        reference=None keeps the line impedance that openEMS works out for a line port.
        """
        driven = [p.excite != 0 for p in self.ports].index(True)
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "engine.log"
            with quiet(log):
                self.fdtd.Run(folder, cleanup=False, numThreads=THREADS)
            text = log.read_text()
            if "end-criteria" not in text.lower() or "reached after" not in text:
                raise RuntimeError(
                    "The field energy did not decay. Reject this run.\n" + text[-800:]
                )
            for p in self.ports:
                p.CalcPort(folder, np.asarray(freq, float), ref_impedance=reference)
        incoming = self.ports[driven].uf_inc
        return np.array([p.uf_ref / incoming for p in self.ports])


def graded(points, fine, coarse, low, high, ratio=1.4):
    """Mesh lines through every point, `fine` apart near them, growing to `coarse` elsewhere."""
    points = sorted({round(p, 6) for p in points})
    lines = [low, high, *points]
    for a, b in zip([low, *points], [*points, high]):
        ends = (a in points, b in points)
        left, right, step_l, step_r = [a], [b], fine, fine
        step_l = fine if ends[0] else coarse
        step_r = fine if ends[1] else coarse
        while right[-1] - left[-1] > step_l + step_r:
            if step_l <= step_r:
                left.append(left[-1] + step_l)
                step_l = min(step_l * ratio, coarse)
            else:
                right.append(right[-1] - step_r)
                step_r = min(step_r * ratio, coarse)
        lines += left + right
    lines = np.unique(np.round(lines, 6))
    keep = [lines[0]]  # drop slivers that would shrink the time step
    fixed = set(points) | {round(high, 6)}
    for v in lines[1:]:
        if v - keep[-1] < fine * 0.4:
            if v in fixed and keep[-1] not in fixed:
                keep[-1] = v
            elif v in fixed:
                keep.append(v)
            continue
        keep.append(v)
    return np.array(keep)


def db20(x):
    return 20 * np.log10(np.abs(x))
