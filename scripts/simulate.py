"""Simulate parts of the circuit with ngspice and compare the results with what the design needs.

    python3 scripts/simulate.py

Values and connections come from parts.json, so a wrong value or a swapped part shows up here.
Coils and capacitors have losses, estimated from their datasheets. The simulation knows nothing
about the board's copper, and chips are replaced by the resistance they show at their pins. It
cannot replace a measurement.
"""

import random
import re
import subprocess
import tempfile
from dataclasses import dataclass
from math import log10, pi
from pathlib import Path

from parts import PARTS_FILE, load_design
from radio_budget import LOW_GAIN_LOSS, POOR, SWITCH_LOSS, TYPICAL

UNITS = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "": 1, "k": 1e3, "M": 1e6}
MEGA = 1e6
TRIALS = 200
# Quality of a coil at 127 MHz with its pads and vias, as in radio_budget.py. It rises with the
# square root of the frequency. The molded coils, above 1 uH, are given at 21.4 MHz.
COIL_QUALITY = 35
LARGE_COIL_QUALITY = 30  # above 100 nH
COIL_FARAD = 0.12e-12  # across each coil
CAPACITOR_OHM = 0.1
COIL_TOLERANCE = 0.02
MOLDED_COIL_TOLERANCE = 0.05  # the J in MLF1608A1R8J
RESISTOR_TOLERANCE = 0.01


def number(value):
    digits, unit = re.match(r"([\d.]+) ?([pnumkM]?)", value).groups()
    return float(digits) * UNITS[unit]


def tolerance(ref, value):
    if ref[0] == "R":
        return RESISTOR_TOLERANCE
    if ref[0] == "L":
        return MOLDED_COIL_TOLERANCE if value > 1e-6 else COIL_TOLERANCE
    if value < 10e-12:
        return 0.25e-12 / value  # the small ones are a quarter of a picofarad either way
    return 0.05 if value <= 1e-9 else 0.1


@dataclass(frozen=True)
class Deck:
    """The named parts and the nets between them."""

    parts: dict
    refs: tuple

    def lines(self, megahertz, copy=0, chance=None):
        """Netlist lines. With `chance`, each value is somewhere within its tolerance."""
        for ref in self.refs:
            part = self.parts[ref]
            value = number(part.value)
            if chance:
                off = tolerance(ref, value)
                value *= chance.uniform(1 - off, 1 + off)
            a, b = ("0" if net == "GND" else f"{net}_{copy}" for net in part.pins.values())
            name, middle = f"{ref}_{copy}", f"{ref}_mid_{copy}"
            if ref[0] == "R":
                yield f"R{name} {a} {b} {value:.6g}"
            elif ref[0] == "C":
                yield f"C{name} {a} {middle} {value:.6g}"
                yield f"R{name} {middle} {b} {CAPACITOR_OHM}"
            else:
                quality = LARGE_COIL_QUALITY if value > 100e-9 else COIL_QUALITY
                quality *= (megahertz / 127) ** 0.5 if value < 1e-6 else 1
                yield f"L{name} {a} {middle} {value:.6g}"
                yield f"R{name} {middle} {b} {2 * pi * megahertz * MEGA * value / quality:.6g}"
                yield f"C{name} {a} {b} {COIL_FARAD}"


def ngspice(lines, analysis, outputs):
    """Run one analysis and return {output: [(x, value), ...]}."""
    with tempfile.TemporaryDirectory() as directory:
        deck, table = Path(directory) / "deck.cir", Path(directory) / "table.txt"
        text = ["* generated", *lines, ".control", "set wr_singlescale", "set numdgt=8", analysis]
        text += [f"wrdata {table} {' '.join(outputs)}", "quit", ".endc", ".end"]
        deck.write_text("\n".join(text) + "\n")
        result = subprocess.run(
            ["ngspice", "-b", str(deck)], capture_output=True, text=True, check=False
        )
        if not table.exists():
            raise RuntimeError(result.stdout + result.stderr)
        rows = [[float(x) for x in line.split()] for line in table.read_text().splitlines()]
    return {out: [(row[0], row[i + 1]) for row in rows] for i, out in enumerate(outputs)}


def losses(deck, source, output, megahertz, ohms=(50, 50), ended=(), trials=0):
    """Loss in dB from one net to another: as drawn, or the least and most of many builds.

    `ohms` are the resistances at both ends. `ended` lists other nets that get 50 ohm.
    """
    chance = random.Random(1)
    lines, outputs = [], []
    for copy in range(trials or 1):
        lines += deck.lines(megahertz, copy, chance if trials else None)
        lines += [
            f"V{copy} in_{copy} 0 AC 1",
            f"RS{copy} in_{copy} {source}_{copy} {ohms[0]}",
            f"RL{copy} {output}_{copy} 0 {ohms[1]}",
            *(f"RE{i}_{copy} {net}_{copy} 0 50" for i, net in enumerate(ended)),
        ]
        outputs.append(f"db(v({output}_{copy}))")
    frequency = megahertz * MEGA
    results = ngspice(lines, f"ac lin 1 {frequency:.0f} {frequency:.0f}", outputs)
    best = 10 * log10(ohms[1] / ohms[0] / 4)  # everything the source can give
    values = [best - rows[0][1] for rows in results.values()]
    return (min(values), max(values)) if trials else values[0]


class Report:
    def __init__(self):
        self.failures = 0

    def check(self, name, value, low, high, unit):
        """`value` is a number or a (least, most) pair. Both have to be within the limits."""
        least, most = value if isinstance(value, tuple) else (value, value)
        good = least >= low and most <= high
        self.failures += not good
        shown = f"{least:.4g}" + (f" to {most:.4g}" if most != least else "")
        limits = [f"at least {low:g}"] * (low > float("-inf"))
        limits += [f"at most {high:g}"] * (high < float("inf"))
        print(f"{'ok  ' if good else 'FAIL'} {name}: {shown} {unit} ({', '.join(limits)})")

    def at_most(self, name, value, limit, unit="dB"):
        self.check(name, value, float("-inf"), limit, unit)

    def at_least(self, name, value, limit, unit="dB"):
        self.check(name, value, limit, float("inf"), unit)


def airband(parts, report):
    filters = {
        "Airband filter 1": (("L1", "C5", "L2", "C6", "L3", "C7"), "ANT", "BPF1_OUT"),
        "Airband filter 2": (("L5", "C12", "L6", "C13", "L7", "C14"), "BPF2_IN", "BPF2_OUT"),
    }
    for name, (refs, source, output) in filters.items():
        deck = Deck(parts, refs)
        loss = losses(deck, source, output, 127.5)
        report.at_most(f"{name}, loss at 127.5 MHz", loss, TYPICAL.filter_loss)
        for f in (118, 137):
            spread = losses(deck, source, output, f, trials=TRIALS)
            report.at_most(f"{name}, loss at {f} MHz, {TRIALS} builds", spread, POOR.filter_loss)
        # FM radio is the strongest thing near the band.
        spread = losses(deck, source, output, 100, trials=TRIALS)
        report.at_least(f"{name}, loss at 100 MHz, {TRIALS} builds", spread, 6)
        # The mixer hears 42.8 MHz above the channel just as well. With both filters that is
        # 26 dB down at worst, which is not much: weather radio is at 162.4 MHz. rf-review.md
        # asks whether it is enough.
        for f in (118 + 42.8, 137 + 42.8):
            spread = losses(deck, source, output, f, trials=TRIALS)
            report.at_least(f"{name}, loss at {f:.1f} MHz, {TRIALS} builds", spread, 13)

    pad = Deck(parts, ("R19", "R20", "R21"))
    report.check("Oscillator pad, loss", losses(pad, "LO_A", "LO_B", 150), 5, 7, "dB")
    pad = Deck(parts, ("R24", "R23", "R22"))
    loss, wanted = losses(pad, "ATT_IN", "ATT_OUT", 21.4), LOW_GAIN_LOSS - SWITCH_LOSS
    report.check("Strong-signal pad, loss", loss, wanted - 0.5, wanted + 0.5, "dB")

    # The crystal filter wants 1500 ohm at both ends.
    matches = {
        "Match into the crystal filter": (("L14", "C37"), "ATT_IF", "XF_IN", (50, 1500)),
        "Match out of the crystal filter": (("L15", "C38"), "XF_OUT", "XF_50", (1500, 50)),
    }
    for name, (refs, source, output, ohms) in matches.items():
        spread = losses(Deck(parts, refs), source, output, 21.4, ohms, trials=TRIALS)
        report.at_most(f"{name}, loss at 21.4 MHz, {TRIALS} builds", spread, POOR.match_loss)


def aircraft(parts, report):
    deck = Deck(parts, ("C60", "L20", "C61"))
    for f in (978, 1090):
        spread = losses(deck, "ANT2", "AMP_IN", f, trials=TRIALS)
        report.at_most(f"Aircraft input filter, loss at {f} MHz, {TRIALS} builds", spread, 1)
    for f, limit in ((137, 40), (400, 15)):
        spread = losses(deck, "ANT2", "AMP_IN", f, trials=TRIALS)
        report.at_least(f"Aircraft input filter, loss at {f} MHz, {TRIALS} builds", spread, limit)

    deck = Deck(parts, ("C100", "L30", "L31", "C101", "C102", "R101"))
    for branch, other, f in (("SPLIT_A", "SPLIT_B", 1090), ("SPLIT_B", "SPLIT_A", 978)):
        spread = losses(deck, "SPLIT_IN", branch, f, ended=(other,), trials=TRIALS)
        # Half of the power is 3 dB. The amplifier in front has gain to spare for the rest.
        report.at_most(f"Splitter, loss at {f} MHz, {TRIALS} builds", spread, 4)


def supply(parts, report):
    """The buck converter raises its output until its feedback pin is at 0.6 V."""
    chance = random.Random(1)
    lines, outputs = [], []
    for copy in range(TRIALS):
        # TLV62569: 0.588 to 0.612 V over temperature.
        lines += Deck(parts, ("R115", "R116")).lines(0, copy, chance)
        lines += [
            f"VREF{copy} ref_{copy} 0 {chance.uniform(0.588, 0.612):.6g}",
            f"E{copy} +3V3_{copy} 0 ref_{copy} BUCK_FB_{copy} 1e6",
        ]
        outputs.append(f"v(+3V3_{copy})")
    # Two points, as ngspice writes no table for one.
    results = ngspice([*lines, "Vx x 0 0", "Rx x 0 1"], "dc Vx 0 1 1", outputs)
    volts = [rows[0][1] for rows in results.values()]
    # Every chip on this rail takes 3.0 to 3.6 V.
    report.check("3.3 V supply", (min(volts), max(volts)), 3.1, 3.5, "V")


def reset(parts, report):
    """The main chip must stay in reset until its supply is up. Espressif asks for 50 us."""
    lines = [*Deck(parts, ("R90", "C90")).lines(0), "V1 +3V3_0 0 PULSE(0 3.3 0 1m)"]
    rows = ngspice(lines, "tran 10u 50m", ["v(S3_EN_0)"])["v(S3_EN_0)"]
    # It counts as low until a quarter of the supply.
    released = next(t for t, volts in rows if volts > 0.25 * 3.3)
    settled = next(t for t, volts in rows if volts > 0.75 * 3.3)
    report.at_least("Main chip, reset after the supply is up", (released - 1e-3) * 1e3, 0.05, "ms")
    report.at_most("Main chip, running after", settled * 1e3, 100, "ms")


def usb(parts, report):
    """The charger's resistor and ours divide 5 V. The main chip reads it."""
    for amperes, kilohms in ((0.5, 56), (1.5, 22), (3, 10)):
        lines = [
            *Deck(parts, ("R31", "R91")).lines(0),
            "V1 vbus 0 5",
            f"RP vbus CC1_0 {kilohms}k",
            "Rpin CC1_SENSE_0 0 10Meg",
            "Vx x 0 0",
            "Rx x 0 1",
        ]
        volts = ngspice(lines, "dc Vx 0 1 1", ["v(CC1_SENSE_0)"])["v(CC1_SENSE_0)"][0][1]
        # USB Type-C 2.0, table 4-36: what a device sees for each current.
        low, high = {0.5: (0.25, 0.61), 1.5: (0.7, 1.16), 3: (1.31, 2.04)}[amperes]
        report.check(f"USB-C, {amperes} A supply reads as", volts, low, high, "V")


def main():
    _, parts = load_design(PARTS_FILE)
    report = Report()
    for circuit in (airband, aircraft, supply, reset, usb):
        circuit(parts, report)
    raise SystemExit(1 if report.failures else 0)


if __name__ == "__main__":
    main()
