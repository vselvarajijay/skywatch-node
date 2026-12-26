"""T14 PE4259 supply and GPIO screens. Sources and limits in docs/rev-e/switch.md."""

from dataclasses import dataclass
from math import exp, inf, log

from parts import load_design
from power_review import Limits, check_topology, rail_limits
from simulate import RESISTOR_TOLERANCE, number

ANALOG = Limits(3.3 * 0.98, 3.3 * 1.02)  # U3, within the LP5907 accuracy conditions
MAX_SUPPLY = 3.3  # PE4259 operating limit
CTRL_ABOVE_SUPPLY = 0.3  # absolute limit, never a design target
PAIR_LOAD = 2 * 20e-6  # test scenario only, data sheet at VDD = CTRL = 3 V
TOL = RESISTOR_TOLERANCE


def check_switches(parts):
    """Reject stale device, wiring, loading or component assumptions."""
    check_topology(parts)
    pins = {
        "U9": ("PE4259-63", ("ATT_IN", "GND", "ATT_THRU", "LOW_GAIN_F", "IF1", "SW_VDD")),
        "U10": ("PE4259-63", ("ATT_OUT", "GND", "ATT_THRU", "LOW_GAIN_F", "ATT_IF", "SW_VDD")),
        "R25": ("0603WAF4701T5E", ("3V3_R", "SW_VDD")),
        "R26": ("0603WAF1002T5E", ("LOW_GAIN", "GND")),
        "R27": ("0603WAF1002T5E", ("LOW_GAIN_F", "LOW_GAIN")),
        "C35": ("CC0603KRX7R9BB104", ("SW_VDD", "GND")),
        "C36": ("GRM1885C1H103JA01D", ("LOW_GAIN_F", "GND")),
    }
    for ref, (mpn, nets) in pins.items():
        p = parts[ref]
        if not p.fitted or p.mpn != mpn or p.pins != {str(i): net for i, net in enumerate(nets, 1)}:
            raise ValueError(f"{ref}: recheck switch circuit")
    driver = parts["U40"]
    if (
        not driver.fitted
        or driver.mpn != "ESP32-S3-WROOM-1-N16R8"
        or driver.pins.get("8") != "LOW_GAIN"
    ):
        raise ValueError("U40: recheck GPIO15")
    for ref, p in parts.items():
        if ref in pins or not p.fitted:
            continue
        for pin, net in p.pins.items():
            if net in {"SW_VDD", "LOW_GAIN", "LOW_GAIN_F"} and (ref, pin) != ("U40", "8"):
                raise ValueError(f"{ref}: additional load on {net}")


@dataclass(frozen=True)
class Bias:
    series: float
    shunt: float = inf  # No pull-down on SW_VDD in Rev D

    def supply(self, source, load):
        """Constant pair current sinks in parallel with the proposed shunt."""
        return (source - self.series * load) / (1 + self.series / self.shunt)

    def corners(self):
        high = Bias(self.series * (1 - TOL), self.shunt * (1 + TOL))
        low = Bias(self.series * (1 + TOL), self.shunt * (1 - TOL))
        return Limits(low.supply(ANALOG.minimum, PAIR_LOAD), high.supply(ANALOG.maximum, 0))


def options(parts):
    check_switches(parts)
    r25 = number(parts["R25"].value)
    return {
        "Rev D": Bias(r25),
        "Add 150k": Bias(r25, 150000),
        "1k / 27k": Bias(1000, 27000),
        "2.2k / 56k": Bias(2200, 56000),
    }


def margins_mv(switch, digital):
    """Headroom at VDD, CTRL absolute ceiling and extrapolated high and low logic levels."""
    return (
        1000 * (MAX_SUPPLY - switch.maximum),
        1000 * (switch.minimum + CTRL_ABOVE_SUPPLY - digital.maximum),
        1000 * (0.8 * digital.minimum - 0.7 * switch.maximum),
        1000 * (0.3 * switch.minimum - 0.1 * digital.maximum),
    )


def decay_peak(ctrl, vdd, tau_ctrl, tau_vdd):
    """Largest CTRL minus VDD during two simultaneous ideal exponential decays."""
    peak = max(0, ctrl - vdd)
    if tau_ctrl > tau_vdd:
        # Only an interior maximum when CTRL decays more slowly than VDD.
        t = log(vdd * tau_ctrl / (ctrl * tau_vdd)) / (1 / tau_vdd - 1 / tau_ctrl)
        if t > 0:
            peak = max(peak, ctrl * exp(-t / tau_ctrl) - vdd * exp(-t / tau_vdd))
    return peak


def shutdown(parts, bias):
    """Ideal U3 output step to zero, zero pair load, initially high GPIO at nominal U43."""
    ctrl = 0.6 * (1 + number(parts["R115"].value) / number(parts["R116"].value))
    vdd = bias.supply(3.3, 0)
    tau_vdd = number(parts["C35"].value) / (1 / bias.series + 1 / bias.shunt)
    tau_ctrl = sum(number(parts[r].value) for r in ("R26", "R27")) * number(parts["C36"].value)
    # Separate hypotheticals: GPIO held high, or released immediately to high impedance.
    held_us = 1e6 * tau_vdd * max(0, log(vdd / (ctrl - CTRL_ABOVE_SUPPLY)))
    return held_us, decay_peak(ctrl, vdd, tau_ctrl, tau_vdd)


def main():
    _, parts = load_design()
    cases = options(parts)
    series = cases["Rev D"].series
    min_ua = 1e6 * (ANALOG.maximum - MAX_SUPPLY) / (series * (1 - TOL))
    print(f"Rev D pair minimum to avoid >3.3 V at high U3 and low R25: {min_ua:.2f} uA")
    print("Scenario only. Logic extrapolated. Shutdown with ideal unloaded RC networks.")
    print(
        "Option       VDD range (V)  margins (mV): VDD CTRLabs HIGH LOW   hold (us)  Hi-Z peak (V)"
    )
    for name, bias in cases.items():
        switch = bias.corners()
        margins = margins_mv(switch, rail_limits(parts))
        held_us, peak = shutdown(parts, bias)
        print(
            f"{name:12} {switch.minimum:.4f}–{switch.maximum:.4f}    "
            + " ".join(f"{m:7.1f}" for m in margins)
            + f"    {held_us:7.1f}     {peak:.3f}"
        )


if __name__ == "__main__":
    main()
