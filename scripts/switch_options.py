"""T14 fixture candidates. See docs/rev-e/switch-options.md for conditional limits."""

from argparse import ArgumentParser
from dataclasses import astuple, dataclass
from itertools import product

from parts import load_design
from simulate import ngspice
from switch_review import ANALOG, PAIR_LOAD, TOL, check_switches

# Trial requirements, not vendor guarantees. Validity requires measurements at the pins.
LEAK = 50e-6  # A, both PE4259 CTRL pins plus released driver and stray currents
FALL = 0.05e6  # V/s, maximum falling slew at SW_VDD
CTRL_CAP = 1e-9  # F, maximum total control node capacitance
RAIL_CAP = 0.7e-6  # F, minimum effective local supply capacitance
SINK_MAX = 0.55  # V, 74LVC1G07 at 3 V, 24 mA, -40 to 85 C


@dataclass(frozen=True)
class Network:
    feed: float = 220
    shunt: float = 2200
    pull: float = 2200
    bleed: float = 22000
    series: float = 180

    def solve(self, source, load, injected, sink):
        """SW_VDD, CTRL, feed current, sink current. None means the drain is released."""
        link = 1 / self.pull
        vdd_g = 1 / self.feed + 1 / self.shunt + link
        ctrl_g = 1 / self.bleed + link
        if sink is not None:
            ctrl_g += 1 / self.series
            injected += sink / self.series
        feed_in = source / self.feed - load
        det = vdd_g * ctrl_g - link**2
        vdd = (feed_in * ctrl_g + injected * link) / det
        ctrl = (injected * vdd_g + feed_in * link) / det
        return (
            vdd,
            ctrl,
            (source - vdd) / self.feed,
            (ctrl - sink) / self.series if sink is not None else 0,
        )

    def track(self, fall=FALL, capacitance=CTRL_CAP, leakage=LEAK):
        """Upper bounds on CTRL - VDD and -CTRL during rail loss. See proof in notes."""
        if min(fall, capacitance, leakage) < 0:
            raise ValueError("Negative magnitude in ramp model")
        worst_r = (1 + TOL) / (1 / self.pull + 1 / self.bleed)
        return worst_r * (leakage + fall * capacitance), worst_r * leakage

    def discharge_budget(self):
        """Residual rail discharge current allowed at 3.3 V with U3 forced to zero."""
        conductance = 1 / self.feed + 1 / self.shunt + 1 / self.pull
        # Include possible negative CTRL at the lower bound.
        _, negative = self.track()
        worst = (3.3 * conductance + negative / self.pull) / (1 - TOL)
        return RAIL_CAP * FALL - worst


def corners(released):
    nominal = astuple(Network())
    for factors in product((1 - TOL, 1 + TOL), repeat=len(nominal)):
        net = Network(*(x * y for x, y in zip(nominal, factors, strict=True)))
        for source, load, injected, sink in product(
            (ANALOG.minimum, ANALOG.maximum),
            (0, PAIR_LOAD),
            (-LEAK, LEAK),
            (None,) if released else (0, SINK_MAX),
        ):
            yield net.solve(source, load, injected, sink)


def ramp_peak(fall=FALL, cap=CTRL_CAP, leakage=LEAK):
    """Independent ngspice check of the released-drain linear ramp, including its DC start."""
    net = Network()
    duration = 3.3 / fall
    pull, bleed = net.pull * (1 + TOL), net.bleed * (1 + TOL)
    step = min(duration / 1000, cap * pull / 100)
    deck = [
        f"Vsupply vdd 0 PWL(0 3.3 {duration} 0)",
        f"Rup vdd ctrl {pull}",
        f"Rd ctrl 0 {bleed}",
        f"Cctrl ctrl 0 {cap}",
        f"Ileak 0 ctrl {leakage}",
    ]
    table = ngspice(deck, f"tran {step} {duration + 5 * pull * cap}", ("v(ctrl)", "v(vdd)"))
    return max(c - v for (_, c), (_, v) in zip(table["v(ctrl)"], table["v(vdd)"], strict=True))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--ngspice", action="store_true")
    args = parser.parse_args()
    _, parts = load_design()
    check_switches(parts)
    print("Proposed fixture only. Limits depend on measured leakage, capacitance and slew.")
    for released in (True, False):
        rows = list(corners(released))
        vdd, ctrl, feed, sink = zip(*rows, strict=True)
        margin = min(c - 0.7 * v if released else 0.3 * v - c for v, c, _, _ in rows)
        print(
            f"{'Released' if released else 'Sinking '} {len(rows)} cases. "
            f"SW_VDD {min(vdd):.4f} to {max(vdd):.4f} V, CTRL {min(ctrl):.4f} to "
            f"{max(ctrl):.4f} V, logic margin {margin * 1000:.1f} mV. "
            f"Peak DC feed {max(feed) * 1000:.3f} mA, sink {max(sink) * 1000:.3f} mA."
        )
    upper, lower = Network().track()
    print(f"CTRL - VDD <= {upper:.3f} V, CTRL >= {-lower:.3f} V under stated conditions.")
    print(f"Remaining discharge current budget {Network().discharge_budget() * 1000:.2f} mA.")
    if args.ngspice:
        for fall, cap in ((FALL, CTRL_CAP), (4 * FALL, CTRL_CAP), (FALL, 10e-9)):
            peak = ramp_peak(fall, cap)
            limit, _ = Network().track(fall, cap)
            if peak > limit + 1e-5:
                raise ValueError("Ramp exceeds analytical bound")
            print(f"{fall * 1e-6:.3f} V/us, {cap * 1e9:g} nF, peak CTRL - VDD {peak:.4f} V")


if __name__ == "__main__":
    main()
