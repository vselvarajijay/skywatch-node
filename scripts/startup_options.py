"""Screen a proposed 3 A Type-C fixture against the fitted power tree. See startup-options.md."""

from argparse import ArgumentParser
from dataclasses import dataclass
from itertools import product
from math import expm1, isfinite, sqrt

import power_review as power
from cc_review import check_sense_paths
from parts import load_design
from simulate import ngspice, number

# TPS259474L and TPS3808G01 DC divider scenarios, 0.1% initial tolerance.
OVLO = (1.183, 1.223)
UV_TRIP = (0.405 * 0.985, 0.405 * 1.015)
SWITCH_R = 0.045  # ohm, use published maximum at the vendor test condition
POWER_MA = 19  # m1421 published operating figure, not a peak bound


def check_board(parts):
    power.check_topology(parts)
    check_sense_paths(parts)
    for ref, (mpn, pins) in {
        "U6": ("MAR-6SM+", "IFA_IN GND IFA_OUT GND"),
        "L11": ("CMI160808U2R2KT", "IFA_OUT IFA_BIAS"),
        "R6": ("0603WAF470JT5E", "IFA_BIAS IFA_SUPPLY"),
        "R7": ("0603WAF470JT5E", "IFA_SUPPLY 5V_R"),
        "C22": ("CL21A106KAYNNNE", "IFA_SUPPLY GND"),
        "C121": ("CL21A226MAQNNNE", "+3V3 GND"),
    }.items():
        part = parts[ref]
        expected = {str(i): n for i, n in enumerate(pins.split(), 1)}
        if not part.assembled or part.mpn != mpn or part.pins != expected:
            raise ValueError(f"Review the bias or charging model for {ref}")


def thresholds(top, bottom, reference, leakage_a):
    """Voltage giving comparator trip across divider, including two leakage polarities."""
    values = [
        ref * (1 + top * a / (bottom * b)) + current * top * a
        for ref, a, b, current in product(
            reference, (0.999, 1.001), (0.999, 1.001), (-leakage_a, leakage_a)
        )
    ]
    return min(values), max(values)


def gate(*, sink_n, rp3_n, valid_voltage, delay_elapsed, tripped):
    """Proposed hardware truth table. A high flag includes Hi-Z with an intact pull-up."""
    return not sink_n and not rp3_n and valid_voltage and delay_elapsed and not tripped


def time_left_ms(report_ms, logic_ms, switch_ms, decay_ms):
    """Budget on an attached Type-C advertisement reduction, not on physical removal."""
    delays = (report_ms, logic_ms, switch_ms, decay_ms)
    if any(t is None for t in delays):
        return None
    if not all(isfinite(t) and t >= 0 for t in delays):
        raise ValueError("Use finite nonnegative delays")
    return 60 - sum(delays)


def ramp_ma(parts, volts, v_per_ms):
    """Direct caps plus the isolated R7/C22 charging peak at end of a linear ramp."""
    if volts <= 0 or v_per_ms <= 0:
        raise ValueError("Positive voltage and slew required")
    r = number(parts["R7"].value)
    cap_uf = 1e6 * number(parts["C22"].value)
    peak = -cap_uf * v_per_ms * expm1(-1000 * volts / (v_per_ms * r * cap_uf))
    return power.caps_uf(parts, "+5V", "5V_R") * v_per_ms, peak


def bias_ma(parts, rail):
    """U6 linearization at 25 C and 16 mA, ignoring L11 DCR. No device corner model."""
    series = sum(number(parts[ref].value) for ref in ("R6", "R7"))
    return (1000 * (rail - 3.5) + 3.3 * 16) / (series + 3.3)


@dataclass(frozen=True)
class Load:
    input_a: float
    protected_v: float
    converter_loss_w: float


def load(vbus, digital_v, digital_a, direct_a, efficiency, switch_r=SWITCH_R):
    """Solve (Iin - Idirect) * (Vbus - R * Iin) = Pdigital / efficiency."""
    if not (0 < efficiency <= 1 and 0 <= switch_r and digital_v > 0):
        raise ValueError("Review converter assumptions")
    if not (digital_a >= 0 and direct_a >= 0 and vbus - switch_r * direct_a > digital_v):
        raise ValueError("Review the operating point")
    p = digital_v * digital_a / efficiency
    v = vbus - switch_r * direct_a
    discriminant = v**2 - 4 * switch_r * p
    if discriminant < 0:
        raise ValueError("Load exceeds supply model")
    protected = (v + sqrt(discriminant)) / 2
    if protected <= digital_v:
        raise ValueError("Insufficient buck input voltage")
    return Load(p / protected + direct_a, protected, p * (1 - efficiency))


def charge_time_us(cap_uf, margin_mv, step_a):
    """Time to use a voltage margin at constant uncompensated current, no ESR or ESL."""
    if cap_uf <= 0 or margin_mv < 0 or step_a <= 0:
        raise ValueError("Review capacitance, remaining margin and current")
    return cap_uf * (margin_mv / 1000) / step_a


def check_spice(parts):
    """Compare charging peaks at the top of the ramp with a transient nodal solution."""
    r = number(parts["R7"].value)
    direct_f = power.caps_uf(parts, "+5V", "5V_R") * 1e-6
    c = number(parts["C22"].value)
    for slew in (1, 2, 5):
        stop = 5e-3 / slew
        lines = [
            f"Vbus vin 0 PWL(0 0 {stop} 5)",
            f"Cload vin 0 {direct_f}",
            f"R7 vin charge {r}",
            f"C22 charge 0 {c}",
        ]
        result = ngspice(lines, f"tran {stop / 10000} {stop}", ["i(vbus)", "v(charge)"])
        ma = -1000 * result["i(vbus)"][-1][1]
        branch = 1000 * (5 - result["v(charge)"][-1][1]) / r
        direct, expected = ramp_ma(parts, 5, slew)
        if abs(branch - expected) > 0.001 or abs(ma - direct - expected) > 0.001:
            raise ValueError(f"Check transient solution at {slew} V/ms: {ma} mA, {branch} mA")
    print("Passive charging model agrees with ngspice within 0.001 mA at sampled ramp endpoints")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--ngspice", action="store_true", help="verify the passive ramp equations")
    args = parser.parse_args()
    rev, parts = load_design()
    check_board(parts)
    if args.ngspice:
        check_spice(parts)
    print(f"Rev {rev} sensitivity screens only. No startup, thermal or USB compliance result.")
    for name, top, bounds, leakage in (
        ("UV falling", 100000, UV_TRIP, 25e-9),
        ("OV rising", 34400, OVLO, 100e-9),
        ("OV falling", 34400, (1.076, 1.116), 100e-9),
    ):
        lo, hi = thresholds(top, 10000, bounds, leakage)
        print(f"{name}: {lo:.3f} to {hi:.3f} V")
    for slew in (1, 2, 5):
        direct, branch = ramp_ma(parts, 5, slew)
        print(f"{slew} V/ms, direct caps {direct:.2f} mA, isolated R7/C22 {branch:.2f} mA")
    for voltage in (4.4, 4.75, 5, 5.25):
        print(f"U6 bias proxy at {voltage:.2f} V on 5V_R: {bias_ma(parts, voltage):.2f} mA")
    rails = power.rail_limits(parts, 60)
    digital_a = power.S3_CAPACITY + power.C5_CAPACITY + POWER_MA / 1000
    for efficiency, direct in product((0.85, 0.90), (0.2, 0.5)):
        case = load(4.6, rails.maximum, digital_a, direct, efficiency)
        print(
            f"4.6 V, {digital_a:.3f} A digital, {direct:.1f} A direct, {efficiency:.0%}: "
            f"{case.input_a:.3f} A, {case.protected_v:.3f} V after switch, "
            f"{case.converter_loss_w:.3f} W converter loss"
        )
    for name, limits in (("Rev D", rails), ("200k/47k", power.divider(200000, 47000, 60))):
        for cap in (number(parts["C121"].value) * 1e6, power.caps_uf(parts, "+3V3", "3V3_A")):
            down, up = (charge_time_us(cap, mv, 1) for mv in limits.margins_mv)
            print(f"{name} {cap:g} uF, 1 A mismatch, down {down:.3f} us / up {up:.3f} us")
    print(f"Illustrative 20 + 1 + 1 + 5 ms shedding budget: {time_left_ms(20, 1, 1, 5)} ms left")
    print("Actual shedding margin unknown. No verified live Rp timing or measured source current.")


if __name__ == "__main__":
    main()
