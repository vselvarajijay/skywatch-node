"""Rev D rail and attachment screens. See docs/rev-d/power.md for scope and sources."""

from dataclasses import dataclass
from itertools import product
from math import exp

from parts import load_design
from simulate import PRECISE_RESISTORS, number

# Regulator and receiver specifications, not measurements on Skywatch.
VFB = (0.588, 0.612)
DIGITAL_MIN = 3.0  # U40, U41
DIGITAL_MAX = 3.3  # U24 operating limit
TCR = 25e-6  # R115, R116, per degree C
S3_CAPACITY = 0.5  # recommended external supply rating, not actual current
C5_CAPACITY = 0.6


@dataclass(frozen=True)
class Limits:
    minimum: float
    maximum: float

    @property
    def margins_mv(self):
        return (self.minimum - DIGITAL_MIN) * 1000, (DIGITAL_MAX - self.maximum) * 1000


def check_topology(parts):
    """Stop using this simplified model if the paths or important ratings change."""
    paths = {
        "J1": {"A4": "+5V", "B4": "+5V", "A9": "+5V", "B9": "+5V", "A5": "CC1", "B5": "CC2"},
        "U43": {"1": "+5V", "2": "GND", "3": "BUCK_SW", "4": "+5V", "5": "BUCK_FB"},
        "U40": {"2": "+3V3", "39": "CC1_SENSE", "38": "CC2_SENSE"},
        "U41": {"2": "+3V3"},
        "U24": dict.fromkeys(("1", "4", "19", "22"), "3V3_A"),
        "U3": {"1": "5V_R", "3": "5V_R", "5": "3V3_R"},
        "U47": {"1": "+5V", "3": "+5V", "5": "3V3_AMP"},
    }
    for ref, pins in paths.items():
        if not pins.items() <= parts[ref].pins.items():
            raise ValueError(f"Check {ref} connections before using the power model")
    pairs = {
        "L33": ("BUCK_SW", "+3V3"),
        "R115": ("+3V3", "BUCK_FB"),
        "R116": ("BUCK_FB", "GND"),
        "R7": ("5V_R", "IFA_SUPPLY"),
        "C22": ("IFA_SUPPLY", "GND"),
        "FB1": ("3V3_R", "3V3_LNA"),
        "FB2": ("3V3_R", "3V3_MIX"),
        "FB3": ("3V3_R", "3V3_CLK"),
        "FB4": ("+5V", "5V_R"),
        "FB5": ("+3V3", "3V3_A"),
        "R31": ("CC1", "GND"),
        "R32": ("CC2", "GND"),
        "R91": ("CC1", "CC1_SENSE"),
        "R92": ("CC2", "CC2_SENSE"),
    }
    for ref, nodes in pairs.items():
        if set(parts[ref].pins.values()) != set(nodes):
            raise ValueError(f"Check {ref} in power model")
    for ref, mpn in {
        "U43": "TLV62569DBVR",
        "U3": "LP5907MFX-3.3/NOPB",
        "U47": "LP5907MFX-3.3/NOPB",
        "R115": "RT0603BRD07220KL",
        "R116": "RT0603BRD0751KL",
    }.items():
        if parts[ref].mpn != mpn:
            raise ValueError(f"Recheck {ref} specifications")


def rail_limits(parts, delta_c=0):
    """Bound independent adverse drift. No ripple, load steps, loss or tracking credit."""
    upper, lower = (number(parts[k].value) for k in ("R115", "R116"))
    return divider(upper, lower, delta_c)


def divider(upper, lower, delta_c=0):
    """Use the same tolerance and TCR for the alternative pair. No BOM changes."""
    if upper <= 0 or lower <= 0:
        raise ValueError("Invalid divider")
    factors = []
    for ref in ("R115", "R116"):
        tol = PRECISE_RESISTORS[ref]
        drift = abs(delta_c) * TCR
        factors.append(((1 - tol) * (1 - drift), (1 + tol) * (1 + drift)))
    corners = [v * (1 + upper * a / (lower * b)) for v, a, b in product(VFB, *factors)]
    return Limits(min(corners), max(corners))


def inductor_peak(vin, vout, load, inductance_uh, frequency_mhz=1.5):
    """TLV62569 equation 3, continuous-conduction estimate at a static load."""
    if not 0 < vout < vin or min(load, inductance_uh, frequency_mhz) <= 0:
        raise ValueError("Review operating point")
    ripple = vout * (1 - vout / vin) / (inductance_uh * frequency_mhz)
    if load <= ripple / 2:
        raise ValueError("Model needs continuous conduction")
    return load + ripple / 2


def caps_uf(parts, *nets):
    """Nominal grounded capacitors on explicitly selected nets."""
    return sum(
        number(p.value) * 1e6
        for ref, p in parts.items()
        if ref.startswith("C")
        and p.fitted
        and "GND" in p.pins.values()
        and set(nets).intersection(p.pins.values())
    )


def branch(parts, volts, time_ms):
    """Step across R7 and C22 alone, no active load. Return (mA, microcoulombs)."""
    if time_ms < 0:
        raise ValueError("Negative time")
    r, c = (number(parts[k].value) for k in ("R7", "C22"))
    residual = exp(-time_ms * 1e-3 / (r * c))
    return 1000 * volts / r * residual, 1e6 * volts * c * (1 - residual)


def main():
    _, parts = load_design()
    check_topology(parts)
    print("Engineering screens only. No measured currents or compliance results.")
    for delta in (0, 60):
        limits = rail_limits(parts, delta)
        lo, hi = limits.margins_mv
        print(
            f"|delta T| {delta} C: {limits.minimum:.4f} to {limits.maximum:.4f} V, "
            f"{lo:.1f} mV down / {hi:.1f} mV up"
        )
        trial = divider(200000, 47000, delta)
        down, up = trial.margins_mv
        print(
            f"  Trial 200k/47k: {trial.minimum:.4f} to {trial.maximum:.4f} V, "
            f"{down:.1f} mV down / {up:.1f} mV up"
        )
    for name, nets in (
        ("VBUS including FB4", ("+5V", "5V_R")),
        ("U43 local and ESPs", ("+3V3",)),
        ("U43 including FB5", ("+3V3", "3V3_A")),
        ("U3 direct", ("3V3_R",)),
        ("U3 including FB1-3", ("3V3_R", "3V3_LNA", "3V3_MIX", "3V3_CLK")),
        ("U47", ("3V3_AMP",)),
    ):
        print(f"{name}: {caps_uf(parts, *nets):.3f} uF nominal")
    for time_ms in (0, 0.47, 0.8, 1, 5):
        ma, uc = branch(parts, 5, time_ms)
        print(f"Isolated 5 V R7/C22 step at {time_ms:g} ms: {ma:.2f} mA, {uc:.2f} uC")
    vout = 0.6 * (1 + number(parts["R115"].value) / number(parts["R116"].value))
    if parts["L33"].mpn != "FTC252012S2R2MBCA" or not parts["L33"].fitted:
        raise ValueError("Review L33 before using the inductor comparison")
    for vin, out, inductance in ((5, vout, 2.2), (5.5, rail_limits(parts).minimum, 1.54)):
        peak = inductor_peak(vin, out, 2, inductance)
        print(
            f"L33 @ {vin} V input, {inductance} uH, 2 A load: {peak:.3f} A peak, "
            f"20–30% above peak: {1.2 * peak:.3f}–{1.3 * peak:.3f} A"
        )
    digital = caps_uf(parts, "+3V3", "3V3_A")
    print(f"U43 at nominal C and 0.8 ms ramp: {digital * vout / 0.8:.1f} mA mean output charging")
    print(
        f"U40 + U41 capacity scenario: {(S3_CAPACITY + C5_CAPACITY) * vout / 5:.3f} A "
        "at 5 V with ideal conversion, excluding other loads"
    )


if __name__ == "__main__":
    main()
