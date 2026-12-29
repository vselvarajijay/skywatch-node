"""Filters with part tolerances in ngspice, checked against scikit-rf.

Values and connections come from hardware/parts.json, through scripts/simulate.py.
"""

import json
import sys
from math import pi

import numpy as np
import skrf

from .common import ROOT, Result, judge, load, save
from .run import structure

sys.path[:0] = [str(ROOT / "scripts")]
import simulate  # noqa: E402
from parts import load_design  # noqa: E402

TRIALS = 200
FILTERS = {
    "airband filter 1": (("L1", "C5", "L2", "C6", "L3", "C7"), "ANT", "BPF1_OUT"),
    "airband filter 2": (("L5", "C12", "L6", "C13", "L7", "C14"), "BPF2_IN", "BPF2_OUT"),
    "aircraft input filter": (("C60", "L20", "C61"), "ANT2_LPF", "AMP_IN"),
}


def nodal(parts, refs, source, output, mhz):
    """The same ladder solved by nodal analysis, and as a scikit-rf network. Loss in dB."""
    w = 2 * pi * mhz * 1e6
    nets = sorted({n for r in refs for n in parts[r].pins.values()} - {"GND"})
    y = np.zeros((len(nets), len(nets)), complex)
    for ref in refs:
        value, kind = simulate.number(parts[ref].value), ref[0]
        if kind == "C":
            z = simulate.CAPACITOR_OHM + 1 / (1j * w * value)
            branch = 1 / z
        else:
            quality = simulate.LARGE_COIL_QUALITY if value > 100e-9 else simulate.COIL_QUALITY
            quality *= (mhz / 127) ** 0.5
            branch = 1 / (w * value * (1j + 1 / quality)) + 1j * w * simulate.COIL_FARAD
        a, b = parts[ref].pins.values()
        for n, m in ((a, b), (b, a)):
            if n != "GND":
                y[nets.index(n), nets.index(n)] += branch
                if m != "GND":
                    y[nets.index(n), nets.index(m)] -= branch
    ends = [nets.index(source), nets.index(output)]
    inner = [i for i in range(len(nets)) if i not in ends]
    reduced = y[np.ix_(ends, ends)]
    if inner:
        reduced = reduced - y[np.ix_(ends, inner)] @ np.linalg.solve(
            y[np.ix_(inner, inner)], y[np.ix_(inner, ends)]
        )
    s = skrf.Network(f=[mhz], f_unit="MHz", s=skrf.network.y2s(reduced[None], 50), z0=50).s[0]
    return -20 * np.log10(abs(s[1, 0]))


def main():
    limits = load("limits.yaml")
    _, parts = load_design(ROOT / "hardware/parts.json")
    most = limits["s_parameters"]["airband_filter_loss_db"]["max"]
    results = []

    def add(name, margin, text, unit="dB", status=None, **data):
        status = status or judge(margin)
        results.append(
            Result(f"circuits/{name}", "circuits", status, "SIMULATED", text, margin, unit, data)
        )

    worst = 0
    for name, (refs, source, output) in FILTERS.items():
        deck = simulate.Deck(parts, refs)
        band = (118, 127.5, 137) if name.startswith("airband") else (978, 1090)
        limit = most if name.startswith("airband") else 1.0  # 1 dB: scripts/simulate.py
        spread = {f: simulate.losses(deck, source, output, f, trials=TRIALS) for f in band}
        loss = max(high for _, high in spread.values())
        text = f"{name}: at most {loss:.2f} dB loss in band over {TRIALS} builds, {limit} allowed"
        add(f"loss/{name}", limit - loss, text)
        for f in band:
            spice = simulate.losses(deck, source, output, f)
            worst = max(worst, abs(spice - nodal(parts, refs, source, output, f)))
        # Rejection of the board's own transmitter, from ideal copper. Report only.
        far = simulate.losses(deck, source, output, 2440)
        text = f"{name}: {far:.0f} dB at 2440 MHz on paper. Copper and pads will lower it"
        add(f"rejection-2440/{name}", None, text, status="INFO", loss=far)
    allowed = limits["solver_quality"]["known_answer_db"]["max"]
    add("cross-check", allowed - worst, f"ngspice and scikit-rf differ by {worst:.4f} dB at most")

    volts = (0.588, 0.612)  # TLV62569 table 6.5 feedback limits
    top, bottom = (simulate.number(parts[r].value) for r in ("R115", "R116"))
    high = volts[1] * (1 + top * 1.001 / (bottom * 0.999))
    low = volts[0] * (1 + top * 0.999 / (bottom * 1.001))
    u24, esp = (limits["power_and_thermal"][k] for k in ("u24_supply_v", "esp_supply_v"))
    text = f"3.2 V rail: {low:.4f} to {high:.4f} V from feedback and divider tolerance"
    add("rail/U24", u24["max"] - high, f"{text}. U24 takes at most {u24['max']} V", "V")
    add("rail/ESP32", low - esp["min"], f"{text}. The ESP32 modules need {esp['min']} V", "V")

    geometry = json.loads((ROOT / "build/audit/geometry.json").read_text())
    save("circuits", structure(geometry, "circuits"), results)


if __name__ == "__main__":
    main()
