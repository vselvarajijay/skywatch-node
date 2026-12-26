"""Rev D voice-path desk checks. Run with python3 scripts/voice_review.py.

The passive calculations use the populated parts and a 50 ohm source. They do not
model mixer conversion, clock output spectra, chip input noise or layout coupling.
See docs/rev-e/voice.md for sources, simplifications and bench checks.
"""

from itertools import product
from math import inf, log10, pi, sqrt

from parts import load_design
from radio_budget import FILTER_OHM, IF_MHZ, SYSTEM_OHM
from simulate import CAPACITOR_OHM, COIL_FARAD, COIL_QUALITY, LARGE_COIL_QUALITY, number, tolerance

# These equations depend on the exact circuit, including the ADL5350's internal
# connection and each MLF1608 suffix. Fail visibly on a topology or model change.
NETWORK = {
    "C30": ("CLK_LO", "LO_A"),
    "R19": ("LO_A", "GND"),
    "R20": ("LO_A", "LO_B"),
    "R21": ("LO_B", "GND"),
    "C31": ("LO_B", "LO_IN"),
    "L8": ("BPF2_OUT", "MIX_RF_LC"),
    "C15": ("MIX_RF_LC", "MIX_RF"),
    "L9": ("MIX_IF", "MIX_IF_LC"),
    "C16": ("MIX_IF", "MIX_IF_LC"),
    "C17": ("MIX_IF_LC", "IF1"),
    "L12": ("IF2", "IF_HI"),
    "C24": ("IF_HI", "GND"),
    "L13": ("IF_HI", "GND"),
    "R13": ("IF_HI", "GND"),
    "C25": ("IF_HI", "AMI"),
}
MODELS = {
    "U5": ("ADL5350ACPZ-R7", {"1": "MIX_RF", "8": "MIX_IF", "3": "LO_IN"}),
    "U7": ("SI4732-A10-GSR", {"8": "AMI"}),
    "U8": ("SI5351A-B-GTR", {"10": "CLK_LO"}),
    "L12": ("MLF1608A1R8JTD25", {}),
    "L13": ("MLF1608E6R8KTA00", {}),
}


def values(parts):
    for ref, ends in NETWORK.items():
        if not parts[ref].fitted or set(parts[ref].pins.values()) != set(ends):
            raise ValueError(f"{ref}: check the passive model against the schematic")
    for ref, (mpn, pins) in MODELS.items():
        part = parts[ref]
        if not part.fitted or part.mpn != mpn or not pins.items() <= part.pins.items():
            raise ValueError(f"{ref}: review the device model and pin assignments")
    internal = {
        "LO_A",
        "LO_B",
        "LO_IN",
        "CLK_LO",
        "IF_HI",
        "AMI",
        "MIX_RF",
        "MIX_IF",
        "MIX_RF_LC",
        "MIX_IF_LC",
    }
    for ref, part in parts.items():
        if ref not in NETWORK and ref not in MODELS and part.fitted:
            if internal.intersection(part.pins.values()):
                raise ValueError(f"{ref}: unmodeled component on a voice node")
    return {ref: number(parts[ref].value) for ref in NETWORK}


def corners(v, refs):
    """All signed tolerance endpoints. No probability or guaranteed bounds implied."""
    # L13 uses a K suffix. The general simulator assumes J for its 2.2 uH coils.
    widths = [0.10 if ref == "L13" else tolerance(ref, v[ref]) for ref in refs]
    for signs in product((-1, 1), repeat=len(refs)):
        yield v | {r: v[r] * (1 + s * t) for r, s, t in zip(refs, signs, widths)}


def cap(w, farads):
    return CAPACITOR_OHM + 1 / (1j * w * farads)


def coil(w, henry, quality, parasitic):
    series = w * henry * (1j + 1 / quality)
    return 1 / (1 / series + 1j * w * parasitic)


def mixer_branches(v, mhz):
    """External branches looking out from U5 pins 1 and 8 with both far ends at 50 Ω."""
    w = 2 * pi * mhz * 1e6
    q = COIL_QUALITY * sqrt(mhz / 127)
    rf = coil(w, v["L8"], q, COIL_FARAD) + cap(w, v["C15"])
    trap = 1 / (1 / coil(w, v["L9"], q, COIL_FARAD) + 1 / cap(w, v["C16"]))
    return SYSTEM_OHM + rf, SYSTEM_OHM + trap + cap(w, v["C17"])


def split_db(v, mhz):
    """Power in BPF2_OUT load relative to IF1 for the same voltage on the common node."""
    z_rf, z_if = mixer_branches(v, mhz)
    return 20 * log10(abs(z_if / z_rf))


def lo_pad(v, mhz):
    """Input impedance and loss with 50 Ω source and load. Includes both coupling caps."""
    w = 2 * pi * mhz * 1e6
    load = SYSTEM_OHM + cap(w, v["C31"])
    right = 1 / (1 / v["R21"] + 1 / load)
    left = 1 / (1 / v["R19"] + 1 / (v["R20"] + right))
    zin = cap(w, v["C30"]) + left
    transfer = left / (SYSTEM_OHM + zin) * right / (v["R20"] + right) * SYSTEM_OHM / load
    return zin, -20 * log10(abs(2 * transfer))


def final_match(v, *, extra_pf=0, ami_ohm=inf, q=LARGE_COIL_QUALITY, srf_mhz=(130, 60)):
    """Input impedance at IF2 and voltage deficit at AMI vs ideal 50 Ω to 1.5 kΩ.

    All extra capacitance is lumped at IF_HI. AN332 gives the programmed capacitance,
    not a measured input impedance. Sweep unknown AMI resistance separately.
    """
    w = 2 * pi * IF_MHZ * 1e6

    def ml(ref, nominal, srf):
        # Infer an equivalent parallel C from nominal L and the selected TDK SRF.
        # Keep it fixed while sweeping L so tolerance actually moves resonance.
        parasitic = 1 / ((2 * pi * srf * 1e6) ** 2 * nominal)
        return coil(w, v[ref], q, parasitic)

    series = ml("L12", 1.8e-6, srf_mhz[0])
    shunt = ml("L13", 6.8e-6, srf_mhz[1])
    ami = 1 / (1 / ami_ohm + 1j * w * 7.095e-12)  # ANTCAP = 1
    coupled = cap(w, v["C25"]) + ami
    y = 1 / shunt + 1 / v["R13"] + 1 / cap(w, v["C24"]) + 1 / coupled + 1j * w * extra_pf * 1e-12
    zin = series + 1 / y
    voltage = 1 / (SYSTEM_OHM + zin) / y * ami / coupled
    ideal = 0.5 * sqrt(FILTER_OHM / SYSTEM_OHM)
    return zin, 20 * log10(ideal / abs(voltage))


def main():
    rev, parts = load_design()
    v = values(parts)
    print(f"Rev {rev}, modeled passive response only")
    print("U5, common-node split in dB (positive favors RF, negative favors IF)")
    print("MHz      nominal  endpoints: min / max     RF ohms          IF ohms")
    for f in (IF_MHZ, 118, 127.5, 137):
        runs = [split_db(c, f) for c in corners(v, ("L8", "C15", "L9", "C16", "C17"))]
        rf, out = mixer_branches(v, f)
        print(
            f"{f:6.1f} {split_db(v, f):8.2f} {min(runs):7.2f} {max(runs):7.2f}  {rf:.1f} {out:.1f}"
        )
    print("U8 LO feed with 50 ohm terminations, MHz / input ohms / loss dB")
    for f in (118 + IF_MHZ, 150, 137 + IF_MHZ):
        z, loss = lo_pad(v, f)
        print(f"{f:6.1f}  {z:.2f}  {loss:.2f}")
    print("U7, AMI voltage deficit in dB against ideal step-up at 21.4 MHz")
    print("pF added    AMI ohms   nominal  endpoints: min / max    IF2 ohms")
    for pf, r in product((0, 1, 2, 5), (inf, 7000)):
        zin, loss = final_match(v, extra_pf=pf, ami_ohm=r)
        runs = [
            final_match(c, extra_pf=pf, ami_ohm=r)[1]
            for c in corners(v, ("L12", "L13", "R13", "C24", "C25"))
        ]
        print(f"{pf:6} {r:12} {loss:8.2f} {min(runs):7.2f} {max(runs):7.2f}   {zin:.1f}")
    print("U7 model sensitivity, 1 pF added, open resistance, Q / L12,L13 SRF MHz / deficit dB")
    for q, srf in product((15, 30, 60), ((130, 60), (90, 40))):
        _, loss = final_match(v, extra_pf=1, q=q, srf_mhz=srf)
        print(f"{q:6} {str(srf):>12} {loss:8.2f}")


if __name__ == "__main__":
    main()
