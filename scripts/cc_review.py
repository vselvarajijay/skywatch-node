"""Check Rev D USB-C current sensing at DC. See docs/rev-e/usb-attach.md."""

from dataclasses import dataclass
from itertools import product

from parts import load_design
from simulate import number, tolerance


@dataclass(frozen=True)
class Advertisement:
    name: str
    pull_5v: float
    pull_3v3: float
    pull_tolerance: float
    current_ua: float
    current_tolerance: float


# USB Type-C 2.5 tables 4-27, 4-28 and section 4.11.3.1.1.
SOURCES = (
    Advertisement("Default", 56000, 36000, 0.20, 80, 0.20),
    Advertisement("1.5 A", 22000, 12000, 0.05, 180, 0.08),
    Advertisement("3.0 A", 10000, 4700, 0.05, 330, 0.08),
)
GROUND_OFFSET = 0.250
ADC_ERROR = 0.050  # ATTEN3 under Espressif test conditions only
PIN_CURRENT = 50e-9  # illustrative DC perturbation, not a SAR acquisition model


def check_sense_paths(parts):
    """Require both channels to match the model, including any additional shunts."""
    if parts["U40"].mpn != "ESP32-S3-WROOM-1-N16R8" or not parts["U40"].fitted:
        raise ValueError("Recheck U40 ADC specifications")
    for net, j1, u40, rd, series in (
        ("CC1", "A5", "39", "R31", "R91"),
        ("CC2", "B5", "38", "R32", "R92"),
    ):
        sense = net + "_SENSE"
        expected = {
            ("J1", j1, net),
            (rd, "1", net),
            (series, "1", net),
            (series, "2", sense),
            ("U40", u40, sense),
        }
        actual = {
            (ref, pin, node)
            for ref, part in parts.items()
            for pin, node in part.pins.items()
            if node in (net, sense) and part.fitted
        }
        if actual != expected or parts[rd].pins != {"1": net, "2": "GND"}:
            raise ValueError(f"Recheck {net} loading")
        for ref, mpn, ohms in ((rd, "0603WAF5101T5E", 5100), (series, "0603WAF1002T5E", 10000)):
            if parts[ref].mpn != mpn or number(parts[ref].value) != ohms:
                raise ValueError(f"Recheck {ref} rating")


def extremes(value, error):
    return value * (1 - error), value * (1 + error)


def dc_window(source, rd_limits, series_max=0, pin_current=0):
    """ADC pin min/max in V. Positive pin current flows toward U40."""
    readings = []
    for rd, load in product(rd_limits, (-pin_current, pin_current)):
        for pull, volts in (
            (source.pull_5v, (4.75 - GROUND_OFFSET, 5.50)),
            (source.pull_3v3, (3.3 * 0.95 - GROUND_OFFSET, 3.3 * 1.05)),
        ):
            for rp, supply in product(extremes(pull, source.pull_tolerance), volts):
                cc = (supply / rp - load) / (1 / rd + 1 / rp)
                readings.append(cc - series_max * load)
        for ua in extremes(source.current_ua, source.current_tolerance):
            readings.append((ua * 1e-6 - load) * rd - series_max * load)
    return min(readings), max(readings)


def min_pad_resistance(rd_min, series_min, allowed):
    """Minimum linear shunt resistance at the ADC pad to stay above the Rd floor."""
    floor = 5100 * (1 - allowed)
    if rd_min <= floor:
        raise ValueError("No shunt margin")
    return max(0, 1 / (1 / floor - 1 / rd_min) - series_min)


def power_up_case(rd_limits, series_limits):
    """Illustrative ideal low at GPIO1/2 during the documented power-up glitch."""
    loads = [1 / (1 / rd + 1 / rs) for rd, rs in product(rd_limits, series_limits)]
    return min(loads), max(loads)


def main():
    _, parts = load_design()
    check_sense_paths(parts)
    print("CC1 / CC2 DC sensitivity only. No load authorization.")
    rd = number(parts["R31"].value)
    series = number(parts["R91"].value)
    rd_limits = extremes(rd, tolerance("R31", rd))
    rmin, rmax = extremes(series, tolerance("R91", series))
    low, high = power_up_case(rd_limits, (rmin, rmax))
    print(f"Ideal GPIO low during startup: {low / 1000:.3f} to {high / 1000:.3f} kΩ at J1")
    last_high = None
    for source in SOURCES:
        low, high = dc_window(source, rd_limits, rmax, PIN_CURRENT)
        print(f"{source.name} pin: {low * 1000:.1f} to {high * 1000:.1f} mV")
        if last_high is not None:
            clearance = (low - last_high) / 2 - ADC_ERROR
            print(f"  remaining error per side at midpoint: {clearance * 1000:.1f} mV")
        last_high = high
    for allowed in (0.20, 0.10):
        pad = min_pad_resistance(rd_limits[0], rmin, allowed)
        print(f"Rd ±{allowed:.0%}: linear shunt at U40 must be at least {pad / 1000:.2f} kΩ")


if __name__ == "__main__":
    main()
