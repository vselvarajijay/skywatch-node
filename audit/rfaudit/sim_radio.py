"""Bit errors with the interferer off and on, for the worst board pairs, in GNU Radio.

This is a simplified receiver: an energy detector for 1090 MHz pulses. It has no blocking, AGC or
synchronizer. Read the trend, not the number.
The interferer is noise at the level that coexist.py works out.
"""

import json

import numpy as np
from gnuradio import analog, blocks, gr

from .coexist import cached_model
from .common import ROOT, Result, load, save, undb
from .layout_rules import structure_hash
from .run import structure

BITS = 200_000
SPS = 8
CASES = {  # victim: (source, dB above sensitivity)
    "adsb_1090": ("phone_link_noise", 3),
}


def collect(source, *chain):
    top, sink = gr.top_block(), blocks.vector_sink_c()
    top.connect(source, *chain, sink)
    top.run()
    return np.array(sink.data())


def noise(power, count, seed):
    """Complex Gaussian noise of this total power."""
    source = analog.noise_source_c(analog.GR_GAUSSIAN, np.sqrt(power), seed)
    return collect(source, blocks.head(gr.sizeof_gr_complex, count))


def ppm(bits, wave_noise):
    """Mode S data: the pulse is in the first or the second half of each microsecond."""
    half = SPS // 2
    first = np.repeat(bits, half).reshape(-1, half)
    wave = np.concatenate([first, 1 - first], axis=1).ravel() * np.sqrt(1.0) + 0j
    seen = wave + wave_noise(len(wave))
    top = gr.top_block()
    source = blocks.vector_source_c(seen.tolist(), False)
    add = blocks.integrate_cc(half)
    power, sink = blocks.complex_to_mag_squared(), blocks.vector_sink_f()
    top.connect(source, add, power, sink)
    top.run()
    halves = np.array(sink.data()).reshape(-1, 2)
    return float(np.mean((halves[:, 0] > halves[:, 1]).astype(int) != bits[: len(halves)]))


def main():
    geometry = json.loads((ROOT / "build/audit/geometry.json").read_text())
    limits, model = load("limits.yaml"), load("model.yaml")
    found = cached_model(geometry, limits, model, structure_hash)
    ratio = limits["coexistence"]["bit_error_increase"]["max_ratio"]
    bits = np.random.default_rng(1).integers(0, 2, BITS)
    results = []
    for victim, (source, above) in CASES.items():
        r = model["receivers"][victim]
        # Signal, receiver noise and interference, all at the connector
        signal = r["sensitivity_dbm"] - r.get("gain_db", 0) + above
        floor = found.noise[victim]
        _, high, low = next(p for p in found.total[victim] if p[0] == source)
        errors = {}
        for name, level in (("off", None), ("on", high), ("on, best case", low)):
            total = undb(floor) + (undb(level) if level is not None else 0)
            spread = SPS * total * 1e0 / undb(signal)  # noise fills SPS times the bandwidth
            errors[name] = ppm(bits, lambda n, p=spread: noise(p, n, 7))
        at_least = 1 / BITS  # nothing smaller can be told apart

        def grew(name, errors=errors, at_least=at_least):
            return max(errors[name], at_least) / max(errors["off"], at_least)

        bad, sure = grew("on") > ratio, grew("on, best case") > ratio
        status = "FAIL" if sure else "UNPROVEN" if bad else "ASSUMED"
        text = (
            f"{source} into {victim}, wanted signal {above} dB above sensitivity: bit errors "
            f"{errors['off']:.1e} off, {errors['on']:.1e} on, {errors['on, best case']:.1e} at best"
        )
        results.append(
            Result(f"radio/{source}/{victim}", "radio", status, "SIMULATED", text,
                   ratio - grew("on"), "x", {"errors": errors})
        )  # fmt: skip
    save("radio", structure(geometry, "model"), results)


if __name__ == "__main__":
    main()
