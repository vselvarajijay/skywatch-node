"""Screen the Rev D aircraft front end and two alternatives, without changing the design.

Run python3 scripts/aircraft_review.py. Model assumptions and vendor sources are in
docs/rev-e/aircraft.md. All ports are nominally 50 ohms. No PCB or receiver noise model.
"""

from argparse import ArgumentParser
from cmath import rect
from dataclasses import dataclass, replace
from itertools import pairwise, product
from math import log10, pi

from parts import load_design
from simulate import CAPACITOR_OHM, COIL_FARAD, COIL_QUALITY, Deck, ngspice, number, tolerance

Z0 = 50
# Mini-Circuits PSA4-5043+ expanded data, pp. 17, 20, 23. Typical at 3.3 V.
# Rows at 950 / 1000 / 1200 MHz, each (S21 dB, NF dB, OP1dB dBm).
SAMPLES = {
    -45: ((18.54, 0.51, 19.41), (18.22, 0.54, 19.57), (17.02, 0.59, 19.66)),
    25: ((18.22, 0.68, 18.87), (17.89, 0.69, 19.03), (16.66, 0.79, 19.15)),
    85: ((18.01, 0.75, 18.22), (17.68, 0.80, 18.35), (16.44, 0.88, 18.57)),
}
DIODE = 0.4e-12  # PESD5V0F1BL at 1 MHz, lumped approximation only
# Mini-Circuits LFCN-1200+ rev P, p. 3, typical at 25 degC: (MHz, dB). At most 1 dB to 1200 MHz.
LOW_PASS = ((50, 0.04), (500, 0.30), (750, 0.34), (1200, 0.73))
CARRIER_SPLIT = 3 + 0.5  # SCN-2-11+, division plus typical excess loss
# Frequency, Rev D branch, typical SAW loss (dB), output coupling capacitor
FREQUENCIES = 137, 400, 900, 978, 1030, 1090
BANDS = ((978, "B", 3.0, "C104"), (1090, "A", 2.3, "C103"))

# Validate the circuit assumed by the closed forms against the actual design.
PINS = {
    "J3": "ANT2 GND",
    "D21": "ANT2 GND",
    "FL4": "ANT2 GND ANT2_LPF GND",
    "C60": "ANT2_LPF HPF_MID",
    "L20": "HPF_MID GND",
    "C61": "HPF_MID AMP_IN",
    "U46": "AMP_OUT GND AMP_IN GND",
    "L35": "AMP_OUT 3V3_AMP",
    "C105": "AMP_OUT SPLIT_IN",
    "C100": "SPLIT_IN GND",
    "L30": "SPLIT_IN SPLIT_A",
    "L31": "SPLIT_IN SPLIT_B",
    "C101": "SPLIT_A GND",
    "C102": "SPLIT_B GND",
    "R101": "SPLIT_A SPLIT_B",
    "FL2": "GND SPLIT_A GND GND SAW_A GND",
    "FL3": "GND SPLIT_B GND GND SAW_B GND",
    "C103": "SAW_A ADSB_RF",
    "C104": "SAW_B UAT_RF",
}
MODELS = {
    "J3": "SMA-J-P-H-ST-EM1",
    "C60": "0603CG2R7C500NT",
    "C61": "0603CG2R7C500NT",
    "L20": "LQW18AN6N8C00D",
    "L35": "LQW18AN47NG00D",
    "U47": "LP5907MFX-3.3/NOPB",
    "D21": "PESD5V0F1BL,315",
    "U46": "PSA4-5043+",
    "FL2": "TA0970A",
    "FL4": "LFCN-1200+",
    "FL3": "TA0689A",
    "U24": "ADSBEE-M1421",
}


def components(parts):
    """Refuse stale models, including any new loads on the RF nets."""
    expected = {
        ref: {str(i): n for i, n in enumerate(nets.split(), 1)} for ref, nets in PINS.items()
    }
    expected["U24"] = {"24": "UAT_RF", "26": "ADSB_RF"}
    expected["U47"] = {"1": "+5V", "2": "GND", "3": "+5V", "5": "3V3_AMP"}
    for ref, mpn in MODELS.items():
        if parts[ref].mpn != mpn:
            raise ValueError(f"{ref} changed, review its RF model")
    for ref, pins in expected.items():
        if not parts[ref].assembled or any(parts[ref].pins.get(i) != n for i, n in pins.items()):
            raise ValueError(f"{ref} does not match the aircraft circuit")
    nets = {n for pins in expected.values() for n in pins.values()} - {"GND", "3V3_AMP", "+5V"}
    for ref, p in parts.items():
        for i, n in p.pins.items():
            if n in nets and i not in expected.get(ref, {}):
                raise ValueError(f"Unexpected load {ref}.{i} on {n}")
    return {ref: number(parts[ref].value) for ref in PINS if ref[0] in "CLR"}


def impedance(values, mhz):
    """Same capacitor ESR and coil loss/parasitics as simulate.Deck for these small parts."""
    jw = 2j * pi * mhz * 1e6
    q = COIL_QUALITY * (mhz / 127) ** 0.5
    z = {}
    for ref, value in values.items():
        if ref.startswith("C"):
            z[ref] = CAPACITOR_OHM + 1 / (jw * value)
        elif ref.startswith("L"):
            series = (1j + 1 / q) * jw.imag * value
            z[ref] = 1 / (1 / series + jw * COIL_FARAD)
        else:
            z[ref] = value
    return z


def loss(v):
    """Transducer loss with 1 V open circuit source and 50 ohms at both ends."""
    return -20 * log10(abs(2 * v))


def low_pass_loss(mhz):
    """FL4 as a matched typical loss. Its reflections are not modeled."""
    for (f1, a), (f2, b) in pairwise(LOW_PASS):
        if f1 <= mhz <= f2:
            return a + (b - a) * (mhz - f1) / (f2 - f1)
    raise ValueError("No FL4 data for this frequency")


def input_loss(z, mhz, diode=DIODE):
    """D21 shunt and C60/L20/C61 ladder. A matched FL4 between them moves D21 to C60's side."""
    y = 2j * pi * mhz * 1e6 * diode
    mid = 1 / (1 / z["L20"] + 1 / (z["C61"] + Z0))
    v = 1 / (1 + Z0 * (y + 1 / (z["C60"] + mid)))
    return loss(v * mid / (z["C60"] + mid) * Z0 / (z["C61"] + Z0))


def input_corners(values, mhz):
    """Endpoint sweep. Neither a statistical distribution nor a guaranteed worst case."""
    varied = {r: tolerance(r, values[r]) for r in ("C60", "L20", "C61")}
    results = []
    for signs in product((-1, 1), repeat=3):
        changes = {
            r: values[r] * (1 + s * t) for (r, t), s in zip(varied.items(), signs, strict=True)
        }
        z = impedance(values | changes, mhz)
        for diode in (DIODE, 0.55e-12):
            results.append(input_loss(z, mhz, diode))
    return min(results), max(results)


def split_nodes(z, branch, other_gamma=0):
    """AMP_OUT to the selected SAW input. L35 terminates in ideal RF ground.

    Solve the two output nodes for 1 V at SPLIT_IN, then apply the Thevenin drive.
    The other branch's filter may reflect with an arbitrary complex coefficient.
    """
    ya, yb = 1 / z["L30"], 1 / z["L31"]
    link = 1 / z["R101"]
    other = (1 - other_gamma) / ((1 + other_gamma) * Z0)
    load_a, load_b = (1 / Z0, other) if branch == "A" else (other, 1 / Z0)
    a = ya + link + 1 / z["C101"] + load_a
    b = yb + link + 1 / z["C102"] + load_b
    det = a * b - link**2
    va, vb = (ya * b + yb * link) / det, (yb * a + ya * link) / det
    y_in = 1 / z["C100"] + ya * (1 - va) + yb * (1 - vb)
    return y_in, {"A": va, "B": vb}[branch]


def split_loss(z, branch, other_gamma=0):
    """Matched source to selected filter, including L35 and C105."""
    y_in, transfer = split_nodes(z, branch, other_gamma)
    parallel = 1 / (1 / Z0 + 1 / z["L35"])
    v_in = (parallel / Z0) / (1 + (parallel + z["C105"]) * y_in)
    return loss(v_in * transfer)


@dataclass(frozen=True)
class Amplifier:
    gain: float
    noise: float
    op1: float

    @property
    def ip1(self):
        return self.op1 - (self.gain - 1)


def amplifier(mhz, temperature=25):
    """Linear interpolation in dB between adjacent vendor samples, no extrapolation."""
    if temperature not in SAMPLES or not 950 <= mhz <= 1200:
        raise ValueError("No U46 data for this frequency or temperature")
    low, mid, high = SAMPLES[temperature]
    if mhz < 1000:
        a, b, weight = low, mid, (mhz - 950) / 50
    else:
        a, b, weight = mid, high, (mhz - 1000) / 200
    return Amplifier(*(x + weight * (y - x) for x, y in zip(a, b, strict=True)))


@dataclass(frozen=True)
class Budget:
    """Matched cascade at reference temperature, excluding U24's own noise."""

    pre: float  # loss before first active device
    post: float = 0  # loss after active device
    amp: Amplifier | None = None

    @property
    def gain(self):
        return (self.amp.gain if self.amp else 0) - self.pre - self.post

    @property
    def noise(self):
        if self.amp is None:
            return -self.gain
        return self.pre + 10 * log10(
            10 ** (self.amp.noise / 10) + (10 ** (self.post / 10) - 1) / 10 ** (self.amp.gain / 10)
        )

    def break_even(self, pad):
        """Module NF in dB giving equal cascade and bare-module noise factors.

        Pad is a hypothetical matched loss after the SAW. There is no finite
        crossover when net power gain is <= 1 for these lossy front ends.
        """
        if pad < 0:
            raise ValueError("A passive pad must have nonnegative attenuation")
        path = replace(self, post=self.post + pad)
        if path.gain <= 0:
            return None
        reciprocal = 10 ** (-path.gain / 10)
        return 10 * log10((10 ** (path.noise / 10) - reciprocal) / (1 - reciprocal))


def compare(values, mhz, branch, saw, capacitor):
    z = impedance(values, mhz)
    carrier = CARRIER_SPLIT + loss(1 / (2 + Z0 * 2j * pi * mhz * 1e6 * DIODE))
    block = loss(Z0 / (2 * Z0 + z[capacitor]))
    amp = amplifier(mhz)
    front = low_pass_loss(mhz) + input_loss(z, mhz)
    return {
        "Passive": Budget(carrier),
        "Rev D": Budget(front, split_loss(z, branch) + saw + block, amp),
        "SAW first": Budget(carrier + saw, block, amp),
    }


def compression(values, mhz, temperature=25):
    """J3 input and power at each matched SAW when U46 reaches CW output P1dB."""
    amp = amplifier(mhz, temperature)
    z = impedance(values, mhz)
    return (
        amp.ip1 + low_pass_loss(mhz) + input_loss(z, mhz),
        amp.op1 - split_loss(z, "A"),
        amp.op1 - split_loss(z, "B"),
    )


def check_spice(parts, values):
    """Cross-check against independent nodal solves from the source netlist in ngspice."""
    outputs = ("db(v(AMP_IN_0))", "db(v(SPLIT_A_0))", "db(v(SPLIT_B_0))")
    for mhz in FREQUENCIES:
        z = impedance(values, mhz)
        for rb in (Z0, 1000):
            lines = list(Deck(parts, tuple(values)).lines(mhz))
            lines += [
                "Vdrive src 0 AC 1",
                "Vbias 3V3_AMP_0 0 0",
                f"Rin src ANT2_LPF_0 {Z0}",
                f"Cesd ANT2_LPF_0 0 {DIODE}",
                f"Rload AMP_IN_0 0 {Z0}",
                f"Rout src AMP_OUT_0 {Z0}",
                f"Ra SPLIT_A_0 0 {Z0}",
                f"Rb SPLIT_B_0 0 {rb}",
                # C103 and C104 are after the unmodeled SAWs. Terminate floating nodes.
                f"Ra1 ADSB_RF_0 0 {Z0}",
                f"Rb1 UAT_RF_0 0 {Z0}",
            ]
            result = ngspice(lines, f"ac lin 1 {mhz}meg {mhz}meg", outputs)
            exact = [loss(1) - result[term][0][1] for term in outputs]
            modeled = [input_loss(z, mhz), split_loss(z, "A", (rb - Z0) / (rb + Z0))]
            if rb == Z0:
                modeled.append(split_loss(z, "B"))
            for name, ref, value in zip(outputs, exact, modeled, strict=False):
                if abs(value - ref) > 1e-5:
                    raise ValueError(f"{mhz} MHz, {rb} ohms, {name}: {value} vs {ref} dB")
    print("ngspice passive sections agree within 0.00001 dB for the sampled cases")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--ngspice", action="store_true", help="cross-check the passive networks")
    args = parser.parse_args()
    rev, parts = load_design()
    values = components(parts)
    if args.ngspice:
        check_spice(parts, values)
    print(f"Rev {rev} J3 to U46, modeled passive loss (dB) without FL4, 50 ohm ports")
    print("   MHz  nominal   endpoint sweep      FL4")
    for f in FREQUENCIES:
        lo, hi = input_corners(values, f)
        nominal = input_loss(impedance(values, f), f)
        print(f"{f:6} {nominal:8.3f}   {lo:6.3f} to {hi:6.3f}   {low_pass_loss(f):6.3f}")
    print("Models are not safe test levels. U24 0 dBm is a decoding endpoint.")
    print("Matched ports, typical U46 at 3.3 V. No pulse, damage or decoder model.")
    print("At U46 1 dB compression, powers in dBm. Only U46 varies with temperature.")
    print("   MHz    degC      J3   FL2 in   FL3 in")
    for f in (978, 1030, 1090):
        for temp in SAMPLES:
            j3, a, b = compression(values, f, temp)
            print(f"{f:6} {temp:7} {j3:7.2f} {a:8.2f} {b:8.2f}")
    print("In-band comparison at 25 degC, NF excludes U24")
    print("   MHz  circuit     gain dB  NF dB  J3 at 0 dBm into U24    J3 at U46 P1dB")
    for band in BANDS:
        f, branch, _, _ = band
        for name, b in compare(values, *band).items():
            comp = f"{b.amp.ip1 + b.pre:.2f} dBm" if b.amp else "n/a"
            print(f"{f:6}  {name:10} {b.gain:7.2f} {b.noise:6.2f} {-b.gain:15.2f} dBm {comp:18}")
        current = compare(values, *band)["Rev D"]
        for pad in (0, 3, 6, 9):
            threshold = current.break_even(pad)
            if threshold is None:
                print(f"After SAW {pad} dB pad, no finite NF crossover")
            else:
                print(
                    f"After SAW {pad} dB pad, net gain {current.gain - pad:.2f} dB, "
                    f"break-even U24 NF {threshold:.2f} dB"
                )
        z = impedance(values, f)
        reflected = [split_loss(z, branch, rect(0.99, d * pi / 180)) for d in range(360)]
        print(
            f"Rev D AMP_OUT to SPLIT_{branch} loss {split_loss(z, branch):.2f} dB matched, "
            f"{min(reflected):.2f} to {max(reflected):.2f} dB with reflective other port"
        )


if __name__ == "__main__":
    main()
