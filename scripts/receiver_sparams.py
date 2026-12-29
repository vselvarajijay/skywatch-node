# /// script
# requires-python = ">=3.11"
# dependencies = ["scikit-rf==2.3.0"]
# ///
"""Use uv run scripts/receiver_sparams.py <vendor ZIP>. See docs/rev-e/rf-model.md.

All reference ports are 50 ohms. Refuse changed source data or unreviewed topology.
The RF characterization fixture is not de-embedded here. This is a linear screen.
"""

import argparse
import hashlib
import math
import tempfile
from pathlib import Path
from zipfile import ZipFile

import aircraft_review as aircraft
import numpy as np
import skrf as rf
from parts import load_design
from simulate import CAPACITOR_OHM, COIL_FARAD, COIL_QUALITY, LARGE_COIL_QUALITY, number

ARCHIVE = "8d6a068918f9d473cfa156612c5718a9a17da61ace62317e9fb001b43675b75b"
TEMPS = {-45: "Minus45degC", 25: "Plus25degC", 85: "Plus85DegC"}
VOICE = {
    "J2": "ANT GND",
    "D4": "ANT GND",
    "L1": "ANT GND",
    "C5": "ANT GND",
    "L2": "ANT BPF1_MID",
    "C6": "BPF1_MID BPF1_OUT",
    "L3": "BPF1_OUT GND",
    "C7": "BPF1_OUT GND",
    "D5": "GND GND BPF1_OUT",
    "TP1": "BPF1_OUT",
    "C8": "BPF1_OUT LNA_IN",
    "U4": "LNA_OUT GND LNA_IN GND",
    "L4": "LNA_OUT 3V3_LNA",
    "C11": "LNA_OUT BPF2_IN",
    "TP2": "BPF2_IN",
    "L5": "BPF2_IN GND",
    "C12": "BPF2_IN GND",
    "L6": "BPF2_IN BPF2_MID",
    "C13": "BPF2_MID BPF2_OUT",
    "L7": "BPF2_OUT GND",
    "C14": "BPF2_OUT GND",
    "L8": "BPF2_OUT MIX_RF_LC",
}


def voice_components(parts):
    for ref, nets in VOICE.items():
        pins = {str(i): net for i, net in enumerate(nets.split(), 1)}
        if not parts[ref].fitted or parts[ref].pins != pins:
            raise ValueError(f"Review schematic and model at {ref}")
    for ref, mpn in {"D4": "PESD5V0F1BL,315", "D5": "BAV99T-7-F", "U4": "PSA4-5043+"}.items():
        if parts[ref].mpn != mpn:
            raise ValueError(f"Unreviewed RF device at {ref}")
    nets = set(" ".join(VOICE.values()).split()) - {"GND", "3V3_LNA", "MIX_RF_LC"}
    for ref, part in parts.items():
        if ref not in VOICE and part.fitted and nets.intersection(part.pins.values()):
            raise ValueError(f"Unexpected load {ref}")
    return {r: number(parts[r].value) for r in VOICE if r.startswith(("L", "C"))}


def device(archive, temp):
    member = f"PSA4-5043+_3.3V_{TEMPS[temp]}.S2P"
    with tempfile.TemporaryDirectory() as directory:
        local = Path(directory) / "device.s2p"
        local.write_bytes(archive.read(member))
        amp = rf.Network(str(local))
    if not np.all(amp.z0 == 50) or np.any(np.diff(amp.f) <= 0):
        raise ValueError("Unexpected port reference or frequency order")
    # Verify port order, amplitude encoding, bias and temperature against published tables.
    points = amp.interpolate([950e6, 1e9, 1.2e9])
    expected = [row[0] for row in aircraft.SAMPLES[temp]]
    np.testing.assert_allclose(points.s_db[:, 1, 0], expected, rtol=0, atol=0.01)
    return amp


def stability(amp):
    """Rollett screen only at the original samples within rated 50–4000 MHz."""
    mask = (amp.f >= 50e6) & (amp.f <= 4e9)
    f = amp.f[mask] / 1e6
    k = amp.stability[mask]
    delta = abs(np.linalg.det(amp.s[mask]))
    if not np.isfinite(k).all() or not np.isfinite(delta).all():
        raise ValueError("Invalid stability data")
    failed = f[(k <= 1) | (delta >= 1)]
    print(f"K min {k.min():.3f} at {f[k.argmin()]:g} MHz, |det S| max {delta.max():.3f}")
    print(f"Unconditional stability test failed at {len(failed)}/{len(f)} samples (MHz)", failed)


def voice_impedances(values, hz):
    jw = 2j * np.pi * hz
    z = {}
    for ref, value in values.items():
        if ref.startswith("C"):
            z[ref] = CAPACITOR_OHM + 1 / (jw * value)
        else:
            q = LARGE_COIL_QUALITY if value > 100e-9 else COIL_QUALITY
            series = jw * value * (1 - 1j / (q * np.sqrt(hz / 127e6)))
            z[ref] = 1 / (1 / series + jw * COIL_FARAD)

    return z


def voice(amp, values, mhz, d5_pf=1.62):
    """J2 → BPF2_OUT. Both ports matched externally, complex impedance inside."""
    freq = rf.Frequency.from_f(mhz, unit="MHz")
    jw = 2j * np.pi * freq.f
    z = voice_impedances(values, freq.f)

    def ladder(series=0, shunt=0):
        abcd = np.broadcast_to(np.eye(2), (len(freq), 2, 2)).astype(complex)
        abcd[:, 0, 1] = series
        abcd[:, 1, 0] = shunt
        return rf.Network(frequency=freq, a=abcd, z0=50)

    def bpf(a, b, c, x, y, w):
        return (
            ladder(shunt=1 / z[a] + 1 / z[x])
            ** ladder(series=z[b] + z[y])
            ** ladder(shunt=1 / z[c] + 1 / z[w])
        )

    before = (
        ladder(shunt=jw * aircraft.DIODE)
        ** bpf("L1", "L2", "L3", "C5", "C6", "C7")
        ** ladder(shunt=jw * d5_pf * 1e-12)
        ** ladder(series=z["C8"])
    )
    after = (
        ladder(shunt=1 / z["L4"])
        ** ladder(series=z["C11"])
        ** bpf("L5", "L6", "L7", "C12", "C13", "C14")
    )
    return before ** amp.interpolate(freq) ** after


def voice_report(amp, values):
    # 25 kHz grid. Separate matched source at BPF2_OUT for reverse leakage.
    band = np.arange(118_000, 137_001, 25) / 1000
    freqs = np.r_[band, band + 21.4, band + 42.8]
    for pf in (0, 1.62, 3):
        result = voice(amp, values, freqs, pf)
        wanted, _, image = np.split(result.s_db[:, 1, 0], 3)
        reverse = np.split(result.s_db[:, 0, 1], 3)[1]
        rejection = wanted - image
        if pf == 1.62:
            print("Voice MHz / forward dB / image discrimination dB / reverse at LO dB")
            for i in (0, len(band) // 2, -1):
                print(f"{band[i]:7.3f} {wanted[i]:7.2f} {rejection[i]:7.2f} {reverse[i]:7.2f}")
        print(
            f"D5 {pf:.2f} pF, gain {wanted.min():.2f} to {wanted.max():.2f} dB,"
            f" worst image {rejection.min():.2f} dB tuned {band[rejection.argmin()]:g},"
            f" largest reverse {reverse.max():.2f} dB at LO {freqs[len(band) + reverse.argmax()]:g}"
        )


def aircraft_gain(s, values, band, gamma=0):
    """Gain to U24. Unselected filter is the variable load at its splitter port."""
    mhz, branch, saw, capacitor = band
    z = aircraft.impedance(values, mhz)
    z0 = aircraft.Z0
    ant = 1 / (1 / z0 + 2j * math.pi * mhz * 1e6 * aircraft.DIODE)
    source = z["C61"] + 1 / (1 / z["L20"] + 1 / (z["C60"] + ant))
    gs = (source - z0) / (source + z0)
    y_in, _ = aircraft.split_nodes(z, branch, gamma)
    load = 1 / (1 / z["L35"] + 1 / (z["C105"] + 1 / y_in))
    gl = (load - z0) / (load + z0)
    # Include multiple reflections between the amplifier and its terminations.
    denominator = (1 - s[0, 0] * gs) * (1 - s[1, 1] * gl) - s[0, 1] * s[1, 0] * gs * gl
    block = aircraft.loss(z0 / (2 * z0 + z[capacitor]))
    return (
        20 * np.log10(abs(s[1, 0] / denominator))
        - aircraft.low_pass_loss(mhz)
        - aircraft.input_loss(z, mhz)
        - aircraft.split_loss(z, branch, gamma)
        - saw
        - block
    )


def aircraft_report(amp, values):
    for band in aircraft.BANDS:
        f = band[0]
        s = amp.interpolate([f * 1e6]).s[0]
        gains = [
            aircraft_gain(s, values, band, 0.99 * np.exp(1j * np.deg2rad(deg)))
            for deg in range(360)
        ]
        print(
            f"J3–U24 {f} MHz {aircraft_gain(s, values, band):.2f} dB,"
            f" other arm |Γ|=0.99 gives {min(gains):.2f} to {max(gains):.2f} dB"
        )


def nodal_gain(amp, mhz, z, pins, drive, observe, device_ports, extra):
    """Check the wave calculation with an independent direct circuit solve.

    Stitch passive branches and the vendor Y matrix into the schematic node matrix.
    A Thevenin source of 2 V and 50 ohms gives 1 V on a matched through line.
    """
    ground = {"GND", "3V3_AMP", "3V3_LNA"}
    names = sorted({n for ref in z for n in pins[ref].split()} - ground)
    matrix = np.zeros((len(names), len(names)), complex)
    source = np.zeros(len(names), complex)
    for ref, impedance in z.items():
        row = np.zeros(len(names))
        for n, sign in zip(pins[ref].split(), (1, -1), strict=True):
            if n not in ground:
                row[names.index(n)] += sign
        matrix += np.outer(row, row) / impedance
    for name, admittance in [(drive, 1 / 50), (observe, 1 / 50), *extra]:
        matrix[names.index(name), names.index(name)] += admittance
    ports = [names.index(n) for n in device_ports]
    matrix[np.ix_(ports, ports)] += amp.interpolate([mhz * 1e6]).y[0]
    source[names.index(drive)] = 2 / 50
    return np.linalg.solve(matrix, source)[names.index(observe)]


def verify(amp, j2, j3):
    checks = 0
    for mhz in (118, 127.5, 137, 139.4, 160.8, 179.8):
        network = voice(amp, j2, [mhz])
        jw = 2j * math.pi * mhz * 1e6
        for drive, observe, idx in [("ANT", "BPF2_OUT", 1), ("BPF2_OUT", "ANT", 0)]:
            direct = nodal_gain(
                amp,
                mhz,
                voice_impedances(j2, mhz * 1e6),
                VOICE,
                drive,
                observe,
                ("LNA_IN", "LNA_OUT"),
                [("ANT", jw * aircraft.DIODE), ("BPF1_OUT", jw * 1.62e-12)],
            )
            np.testing.assert_allclose(network.s[0, idx, 1 - idx], direct, rtol=1e-8, atol=1e-11)
            checks += 1
    for band in aircraft.BANDS:
        mhz, branch, saw, cap = band
        z = aircraft.impedance(j3, mhz)
        block, low_pass = aircraft.loss(50 / (100 + z[cap])), aircraft.low_pass_loss(mhz)
        for ref in ("C103", "C104"):
            del z[ref]
        other = "SPLIT_A" if branch == "B" else "SPLIT_B"
        for gamma in (0, 0.99, -0.99, 0.99j, -0.99j):
            direct = nodal_gain(
                amp,
                mhz,
                z,
                aircraft.PINS,
                "ANT2_LPF",
                "SPLIT_" + branch,
                ("AMP_IN", "AMP_OUT"),
                [
                    ("ANT2_LPF", 2j * math.pi * mhz * 1e6 * aircraft.DIODE),
                    (other, (1 - gamma) / (50 * (1 + gamma))),
                ],
            )
            calc = aircraft_gain(amp.interpolate([mhz * 1e6]).s[0], j3, band, gamma)
            np.testing.assert_allclose(
                calc, 20 * math.log10(abs(direct)) - low_pass - saw - block, atol=1e-8, rtol=0
            )
            checks += 1
    print(f"{checks} nodal checks passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.archive.read_bytes()).hexdigest() != ARCHIVE:
        raise ValueError("Different characterization archive. Review fixture and bias first.")
    _, parts = load_design()
    j2 = voice_components(parts)
    j3 = aircraft.components(parts)
    print("PSA4-5043+ at 3.3 V, TB-471+ data. Linear approximations, no board or mixer model.")
    with ZipFile(args.archive) as archive:
        for temp in TEMPS:
            amp = device(archive, temp)
            print(f"\nDevice temperature {temp} °C")
            verify(amp, j2, j3)
            stability(amp)
            voice_report(amp, j2)
            aircraft_report(amp, j3)


if __name__ == "__main__":
    main()
