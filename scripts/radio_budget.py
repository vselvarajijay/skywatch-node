"""Calculate the Rev C tower radio's gain, noise, filters and 50 ohm track.

    python3 scripts/radio_budget.py

Everything here is calculated from datasheet values. Nothing has been measured.
Voltages are across 50 ohm at the antenna connector.
"""

import random
from dataclasses import dataclass, replace
from math import log, log10, pi, sqrt, tanh

BAND_MHZ = (118, 127.5, 137)
IF_MHZ = 21.4
SYSTEM_OHM = 50
FILTER_OHM = 1500  # the crystal filter's own impedance, which the Si4732 sees
THERMAL_NOISE = 1.380649e-23 * 290  # watts per hertz
OVERLOAD_VOLTS = 0.3  # Si4732 AM input, rms

WANTED_SNR_DB = 10
MODULATION = 0.3
AUDIO_HZ = 3000


def db(ratio):
    return 10 * log10(ratio)


def ratio(decibels):
    return 10 ** (decibels / 10)


# --- Gain and noise ----------------------------------------------------------


@dataclass(frozen=True)
class Radio:
    """Losses, gains and noise figures in dB. Sources: hardware/sensor-board-rev-c/rf-review.md."""

    filter_loss: float = 2.5  # each of the two bandpass filters, calculated below
    lna_gain: float = 23.8
    lna_noise: float = 0.7
    mixer_loss: float = 6.7
    if_amplifier: tuple | None = (11.8, 2.5)  # gain and noise with its 10 dB pad
    match_loss: float = 1.2
    crystal_loss: float = 2
    receiver_microvolts: float = 25  # Si4732 AM sensitivity: 26 dB S/N, 30 % AM, 2 kHz filter

    def stages(self):
        """Return [(name, gain, noise figure)]. A lossy stage's noise figure is its loss."""
        losses = {"Connector and ESD part": 0.1, "Filter 1": self.filter_loss}
        after = {"IF match": self.match_loss, "Crystal filter": self.crystal_loss}
        return [
            *((name, -loss, loss) for name, loss in losses.items()),
            ("LNA", self.lna_gain, self.lna_noise),
            ("Filter 2", -self.filter_loss, self.filter_loss),
            ("Mixer", -self.mixer_loss, self.mixer_loss),
            *([("IF amplifier and pad", *self.if_amplifier)] if self.if_amplifier else []),
            *((name, -loss, loss) for name, loss in after.items()),
        ]


def cascade(radio):
    """Return [(name, gain, noise figure, total gain, total noise figure)] in dB."""
    gain, factor, rows = 1, 1, []
    for name, stage_gain, noise in radio.stages():
        factor += (ratio(noise) - 1) / gain
        gain *= ratio(stage_gain)
        rows.append((name, stage_gain, noise, db(gain), db(factor)))
    return rows


def performance(radio):
    """Return (sensitivity in µV, overload level in dBm, total noise figure in dB)."""
    *_, gain, noise = cascade(radio)[-1]
    # The match keeps the power and raises the voltage from 50 to 1500 ohm.
    voltage_gain = sqrt(ratio(gain) * FILTER_OHM / SYSTEM_OHM)
    # The receiver chip's own noise per root hertz, worked back from its sensitivity.
    noise_bandwidth = 2 * 2000 / MODULATION**2
    chip_noise = radio.receiver_microvolts * 1e-6 / sqrt(ratio(26) * noise_bandwidth)
    source_noise = sqrt(THERMAL_NOISE * SYSTEM_OHM)
    factor = ratio(noise) + (chip_noise / (voltage_gain * source_noise)) ** 2
    carrier = ratio(WANTED_SNR_DB) * 2 * AUDIO_HZ / MODULATION**2 * THERMAL_NOISE * factor
    overload = (OVERLOAD_VOLTS / voltage_gain) ** 2 / SYSTEM_OHM
    return sqrt(carrier * SYSTEM_OHM) * 1e6, db(overload * 1000), db(factor)


def overload_distance(overload_dbm, transmitter_watts=5, megahertz=127.5):
    """Metres within which a transmitter on the tuned channel overloads the receiver.

    Free space, clear view, and antennas with no gain at both ends.
    """
    path_loss = db(transmitter_watts * 1000) - overload_dbm
    return 10 ** ((path_loss + 27.55 - 20 * log10(megahertz)) / 20)


TYPICAL = Radio()
# Every part at the poor end at once.
POOR = Radio(
    filter_loss=3.7,
    lna_gain=22,
    lna_noise=1.2,
    mixer_loss=8,
    match_loss=2,
    crystal_loss=3,
    receiver_microvolts=35,
)
CASES = {
    "Typical": TYPICAL,
    "Poor parts": POOR,
    # The Si4732's datasheet gives its sensitivity at 520 kHz, not at 21.4 MHz.
    "Poor parts, Si4732 6 dB worse at 21.4 MHz": replace(POOR, receiver_microvolts=70),
}


# --- Bandpass filter ---------------------------------------------------------


@dataclass(frozen=True)
class Bandpass:
    """Coil and capacitor to ground, coil and capacitor in series, then the first pair again."""

    shunt_henry: float = 12e-9
    shunt_farad: float = 130e-12
    series_henry: float = 330e-9
    series_farad: float = 4.7e-12
    shunt_quality: float = 35  # with an allowance for the pads and vias
    series_quality: float = 30

    def loss(self, megahertz):
        """Loss in dB between 50 ohm ends."""
        w = 2 * pi * megahertz * 1e6
        scale = sqrt(megahertz / 127)  # coil quality rises with frequency

        def coil(henry, quality, stray_farad=0):
            series = 1j * w * henry + w * henry / (quality * scale)
            return 1 / (1 / series + 1j * w * stray_farad)

        capacitor_leak = w * self.shunt_farad / 500
        y = 1 / coil(self.shunt_henry, self.shunt_quality)
        y += 1j * w * self.shunt_farad + capacitor_leak
        z = coil(self.series_henry, self.series_quality, stray_farad=0.12e-12)
        z += 1 / (1j * w * self.series_farad) + 0.3
        a, b, c = 1 + z * y, z, y * (2 + z * y)
        return -20 * log10(abs(2 / (2 * a + b / SYSTEM_OHM + c * SYSTEM_OHM)))


def worst_losses(design, frequencies, trials=800):
    """Return {MHz: (least, most)} loss with coils at 2 % and capacitors at 5 %.

    The 4.7 pF part is 0.25 pF, which is a little more than 5 %.
    """
    chance = random.Random(1)
    tolerances = {
        "shunt_henry": 0.02,
        "shunt_farad": 0.05,
        "series_henry": 0.02,
        "series_farad": 0.054,
    }
    losses = {f: [] for f in frequencies}
    for _ in range(trials):
        changed = {
            name: getattr(design, name) * chance.uniform(1 - t, 1 + t)
            for name, t in tolerances.items()
        }
        trial = replace(design, **changed)
        for f in frequencies:
            losses[f].append(trial.loss(f))
    return {f: (min(values), max(values)) for f, values in losses.items()}


# --- 50 ohm track ------------------------------------------------------------


def track_impedance(width, gap, height, permittivity, thickness=0.035):
    """Impedance of a track with ground on both sides and below, in ohm. Lengths in mm.

    Conformal mapping, from Wadell, "Transmission Line Design Handbook", with the
    usual correction for copper thickness. The board maker's own figure decides.
    """

    def elliptic(k):
        a, b = 1, sqrt(1 - k * k)
        while abs(a - b) > 1e-12:
            a, b = (a + b) / 2, sqrt(a * b)
        return pi / 2 / a

    def quotient(k):
        return elliptic(k) / elliptic(sqrt(1 - k * k))

    extra = 1.25 * thickness / pi * (1 + log(4 * pi * width / thickness))
    inner, outer = width + extra, width + 2 * gap - extra
    beside = quotient(inner / outer)
    below = quotient(tanh(pi * inner / 4 / height) / tanh(pi * outer / 4 / height))
    effective = (1 + permittivity * below / beside) / (1 + below / beside)
    return 60 * pi / sqrt(effective) / (beside + below)


def main():
    print("Gain and noise, typical parts, dB")
    print(f"{'':24}{'gain':>7}{'noise':>7}{'total gain':>12}{'total noise':>13}")
    for name, gain, noise, total_gain, total_noise in cascade(TYPICAL):
        print(f"{name:24}{gain:7.1f}{noise:7.1f}{total_gain:12.1f}{total_noise:13.1f}")

    print(f"\nSensitivity for {WANTED_SNR_DB} dB S/N, {MODULATION:.0%} AM, and overload level")
    for name, radio in CASES.items():
        for label, case in (
            ("IF amplifier fitted", radio),
            ("IF amplifier bypassed", replace(radio, if_amplifier=None)),
        ):
            microvolts, overload, noise = performance(case)
            print(
                f"{name:43}{label:23}{microvolts:5.2f} µV {overload:5.0f} dBm, NF {noise:4.1f} dB"
            )

    print("\nA 5 W handheld on the tuned channel overloads the receiver chip within")
    for label, case in (
        ("IF amplifier fitted", TYPICAL),
        ("IF amplifier bypassed", replace(TYPICAL, if_amplifier=None)),
    ):
        print(f"{label:23}{overload_distance(performance(case)[1]):5.0f} m")

    print("\nOne bandpass filter's loss in dB, nominal and with part tolerances")
    frequencies = (88, 100, 108, *BAND_MHZ, *(f + 2 * IF_MHZ for f in BAND_MHZ))
    for f, (least, most) in worst_losses(Bandpass(), frequencies).items():
        print(f"{f:6.1f} MHz {Bandpass().loss(f):6.1f}   {least:.1f} to {most:.1f}")


if __name__ == "__main__":
    main()
