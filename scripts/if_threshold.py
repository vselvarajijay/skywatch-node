"""T04 sensitivity allocation at the IF2 split. See docs/rev-d/if-threshold.md."""

from argparse import ArgumentParser
from dataclasses import dataclass, replace
from math import isfinite, sqrt

import radio_budget as rb
import voice_review as voice
from parts import load_design
from simulate import number

# Carrier power for the proposed AM criterion with a 290 K source and noise factor 1.
IDEAL_W = rb.THERMAL_NOISE * rb.ratio(rb.WANTED_SNR_DB) * 2 * rb.AUDIO_HZ / rb.MODULATION**2
TARGET_W = (1e-6) ** 2 / rb.SYSTEM_OHM  # 1 uV RMS into a matched 50 ohm load at J2
# MAR-6SM+ pp. 5-7, 25 C, gain and NF (dB) at 20 and 30 MHz. Bias in mA.
U6 = {
    12: ((19.68, 2.33), (19.63, 2.27)),
    16: ((21.93, 2.12), (21.89, 2.14)),
    20: ((23.08, 2.03), (23.06, 2.07)),
}


def check_split(parts):
    """Bind the fixture plane, output pad and active chain to the existing design."""
    values = voice.values(parts)
    for ref, mpn in {
        "U4": "PSA4-5043+",
        "U6": "MAR-6SM+",
        "U9": "PE4259-63",
        "U10": "PE4259-63",
        "FL1": "ECS-96SMF21A15",
    }.items():
        if not parts[ref].fitted or parts[ref].mpn != mpn:
            raise ValueError(f"{ref} changed, review upstream budget")
    for ref, ohm, net in (
        ("R8", 150, {"IFA_PAD", "GND"}),
        ("R9", 39, {"IFA_PAD", "IF2"}),
        ("R10", 150, {"IF2", "GND"}),
    ):
        p = parts[ref]
        if not p.fitted or number(p.value) != ohm or set(p.pins.values()) != net:
            raise ValueError(f"{ref} changed, review U6 output pad")
    nodes = {r for r, p in parts.items() if p.fitted and "IF2" in p.pins.values()}
    if nodes != {"TP4", "R9", "R10", "L12"}:
        raise ValueError("Review IF2 split and loading")
    return values


def with_u6(radio, ma):
    """Substitute only the active IF amp data and the matched pi pad's noise and loss."""
    if not 20 <= rb.IF_MHZ <= 30 or ma not in U6:
        raise ValueError("No U6 samples for this IF or bias")
    low, high = U6[ma]
    gain, nf = (a + (b - a) * (rb.IF_MHZ - 20) / 10 for a, b in zip(low, high, strict=True))
    loss = rb.pad_loss(150, 39)
    combined = rb.db(rb.ratio(nf) + (rb.ratio(loss) - 1) / rb.ratio(gain))
    return replace(radio, if_amplifier=(gain - loss, combined))


def dbm(watts):
    return rb.db(1000 * watts)


def uv(watts):
    """Matched 50 ohm reference, not the voltage on an arbitrary load."""
    return 1e6 * sqrt(watts * rb.SYSTEM_OHM)


def ami_uv(watts, deficit_db):
    """Illustrative pin voltage given the actual final-match model's voltage deficit."""
    return uv(watts) * sqrt(rb.FILTER_OHM / rb.SYSTEM_OHM / rb.ratio(deficit_db))


@dataclass(frozen=True)
class Front:
    gain_db: float
    nf_db: float

    @classmethod
    def from_radio(cls, radio):
        upstream, match = rb.cascade(radio)[-2:]
        if upstream[0] != "IF amplifier and pad" or match[0] != "Match to the Si4732":
            raise ValueError("Review IF2 boundary in radio_budget")
        return cls(*upstream[-2:])

    def limit(self, reserve_db=1.0):
        """Maximum IF2 fixture carrier threshold, W. None if upstream alone exceeds budget."""
        if (
            not all(map(isfinite, (self.gain_db, self.nf_db, reserve_db)))
            or min(self.nf_db, reserve_db) < 0
        ):
            raise ValueError("Expected finite gain and nonnegative finite NF and reserve")
        margin = TARGET_W / rb.ratio(reserve_db) - IDEAL_W * rb.ratio(self.nf_db)
        return None if margin < 0 else IDEAL_W + rb.ratio(self.gain_db) * margin

    def corners(self, gain_bound_db, nf_bound_db):
        """Adverse then favorable ends of independent rectangular engineering bounds."""
        if not all(isfinite(v) and v >= 0 for v in (gain_bound_db, nf_bound_db)):
            raise ValueError("Bounds must be finite and nonnegative")
        return (
            Front(self.gain_db - gain_bound_db, self.nf_db + nf_bound_db),
            Front(self.gain_db + gain_bound_db, max(0, self.nf_db - nf_bound_db)),
        )


def assess(limits, if_dbm, if_bound_db):
    """Compare an estimated IF threshold interval with adverse and favorable allocations."""
    if not isfinite(if_dbm) or not isfinite(if_bound_db) or if_bound_db < 0:
        raise ValueError("Invalid IF measurement or bound")
    adverse, favorable = limits
    lower, upper = if_dbm - if_bound_db, if_dbm + if_bound_db
    if lower < dbm(IDEAL_W):
        return "check calibration and noise model"
    if favorable is None or lower > dbm(favorable):
        return "misses allocation"
    if adverse is not None and upper <= dbm(adverse):
        return "within allocation"
    return "inconclusive"


def report(name, front, reserve_db, deficit):
    power = front.limit(reserve_db)
    level = (
        f"{dbm(power):8.3f} dBm {uv(power):7.3f} uV {ami_uv(power, deficit):7.3f} uV"
        if power is not None
        else "upstream alone exceeds budget"
    )
    print(f"{name:21} {front.gain_db:7.3f} {front.nf_db:7.3f} {level}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--reserve-db", type=float, default=1.0, help="J2 concurrency reserve")
    for arg in ("gain-db", "nf-db", "gain-bound-db", "nf-bound-db", "if-dbm", "if-bound-db"):
        parser.add_argument("--" + arg, type=float)
    args = parser.parse_args()
    _, parts = load_design()
    values = check_split(parts)
    _, deficit = voice.final_match(values, extra_pf=1, ami_ohm=7000)
    print("21.4 MHz carrier at IF2 for 10 dB audio SNR. Allocation only, no hardware result.")
    print("AMI is illustrative with 7 kohm and 1 pF extra. IF2 is a matched 50 ohm reference.")
    print("J2-to-IF2 scenario    gain dB   NF dB     IF2 power   IF2 RMS    AMI RMS")
    for name, radio in (("Typical", rb.TYPICAL), ("Poor", rb.POOR)):
        report(name, Front.from_radio(radio), args.reserve_db, deficit)
        for ma in U6:
            front = Front.from_radio(with_u6(radio, ma))
            report(f"{name}, U6 {ma} mA", front, args.reserve_db, deficit)
    measured = (args.gain_db, args.nf_db, args.gain_bound_db, args.nf_bound_db)
    if any(x is not None for x in (*measured, args.if_dbm, args.if_bound_db)):
        if None in measured or None in (args.if_dbm, args.if_bound_db):
            parser.error("Provide gain, NF, IF2 threshold and all three bounds together")
        front = Front(args.gain_db, args.nf_db)
        bad, good = front.corners(args.gain_bound_db, args.nf_bound_db)
        report("Adverse", bad, args.reserve_db, deficit)
        report("Favorable", good, args.reserve_db, deficit)
        limits = (bad.limit(args.reserve_db), good.limit(args.reserve_db))
        print("Conditional screen:", assess(limits, args.if_dbm, args.if_bound_db))


if __name__ == "__main__":
    main()
