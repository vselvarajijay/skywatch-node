"""Calculate the tower radio's gain, noise, filters and 50 ohm track.

    python3 scripts/radio_budget.py          sensor board Rev C
    python3 scripts/radio_budget.py radio    USB radio board

Everything here is calculated from datasheet values. Nothing has been measured.
Voltages are across 50 ohm at the antenna connector.
"""

import random
import sys
from dataclasses import dataclass, replace
from math import log, log10, pi, sqrt, tanh

BAND_MHZ = (118, 127.5, 137)
IF_MHZ = 21.4
SYSTEM_OHM = 50
FILTER_OHM = 1500  # what the crystal filter needs at both ends, and what the Si4732 sees
THERMAL_NOISE = 1.380649e-23 * 290  # watts per hertz
OVERLOAD_VOLTS = 0.3  # Si4732 AM input, rms

# Input level at which each stage's gain has dropped by 1 dB, in dBm. An amplifier's is its
# datasheet output level less its gain, plus 1. Each is given at the nearest frequency the
# datasheet has: 50 MHz for the LNA, 820 MHz for the mixer, 500 MHz for the IF amplifier.
COMPRESSION = {"LNA": 15.8 - 23.8 + 1, "Mixer": 19.8, "IF amplifier and pad": 3.7 - 21.8 + 1}
CRYSTAL_FILTER = "Crystal filter"
# How far the crystal filter holds down a signal this many kHz off the channel, in dB. ECS
# guarantees 18 dB at 25 kHz, and 70 dB at 910 kHz on the low side only. The figure at 100 kHz
# continues the first one at the 12 dB per octave of a two-pole filter.
OFF_CHANNEL_KHZ = {0: 0, 25: 18, 100: 42, 1000: 70}
# Speech raises an AM signal's peaks above its carrier, and the amplifiers must pass the peaks.
PEAK_MODULATION = 0.85

WANTED_SNR_DB = 10
MODULATION = 0.3
AUDIO_HZ = 3000

# The most a handheld may radiate outside its own channel. ETSI EN 300 676-1 V1.5.2, 7.5.3 and
# 7.6.3: 60 dB below the carrier in the next 25 kHz channel, then -130 dB per hertz.
NEXT_CHANNEL_DB = -60
TRANSMITTER_NOISE_DB_HZ = -130


def db(ratio):
    return 10 * log10(ratio)


def ratio(decibels):
    return 10 ** (decibels / 10)


def pad_loss(shunt_ohm, series_ohm):
    """Loss in dB of a resistor to ground, one in series and the first again, between 50 ohm."""
    a = 1 + series_ohm / shunt_ohm
    c = (2 + series_ohm / shunt_ohm) / shunt_ohm
    return 20 * log10((2 * a + series_ohm / SYSTEM_OHM + c * SYSTEM_OHM) / 2)


SWITCH_LOSS = 2 * 0.35  # two PE4259
LOW_GAIN_LOSS = SWITCH_LOSS + pad_loss(51, 820)
RADIO_BOARD_IF_GAIN = 21.8 - pad_loss(150, 39)


# --- Gain and noise ----------------------------------------------------------


@dataclass(frozen=True)
class Radio:
    """Losses, gains and noise figures in dB. Sources: rf-review.md of each board."""

    filter_loss: float = 2.5  # each of the two bandpass filters, calculated below
    lna_gain: float = 23.8
    lna_noise: float = 0.7
    mixer_loss: float = 6.7
    switch_loss: float = SWITCH_LOSS  # LOW_GAIN_LOSS with the 30 dB pad switched in
    match_loss: float = 1.2  # each one
    crystal_loss: float = 2
    if_amplifier: tuple | None = (11.8, 2.5)  # gain and noise with its 10 dB pad
    receiver_microvolts: float = 25  # Si4732 AM sensitivity: 26 dB S/N, 30 % AM, 2 kHz filter
    # Rev C amplifies and then filters. The USB radio board filters first.
    filter_first: bool = False

    def stages(self):
        """Return [(name, gain, noise figure)]. A lossy stage's noise figure is its loss."""
        losses = {"Connector and ESD part": 0.1, "Filter 1": self.filter_loss}
        match = -self.match_loss, self.match_loss
        crystal = CRYSTAL_FILTER, -self.crystal_loss, self.crystal_loss
        amplifier = [("IF amplifier and pad", *self.if_amplifier)] if self.if_amplifier else []
        if self.filter_first:
            last = [("Match up", *match), crystal, ("Match down", *match), *amplifier]
            last.append(("Match to the Si4732", *match))
        else:
            last = [*amplifier, ("IF match", *match), crystal]
        return [
            *((name, -loss, loss) for name, loss in losses.items()),
            ("LNA", self.lna_gain, self.lna_noise),
            ("Filter 2", -self.filter_loss, self.filter_loss),
            ("Mixer", -self.mixer_loss, self.mixer_loss),
            ("Switched pad", -self.switch_loss, self.switch_loss),
            *last,
        ]


def cascade(radio):
    """Return [(name, gain, noise figure, total gain, total noise figure)] in dB."""
    gain, factor, rows = 1, 1, []
    for name, stage_gain, noise in radio.stages():
        factor += (ratio(noise) - 1) / gain
        gain *= ratio(stage_gain)
        rows.append((name, stage_gain, noise, db(gain), db(factor)))
    return rows


def low_gain(radio):
    return replace(radio, switch_loss=radio.switch_loss + LOW_GAIN_LOSS - SWITCH_LOSS)


def voltage_gain_to_chip(radio):
    """The IF match keeps the power and raises the voltage from 50 to 1500 ohm."""
    return sqrt(ratio(cascade(radio)[-1][3]) * FILTER_OHM / SYSTEM_OHM)


def overload_levels(radio, off_channel_khz=0):
    """Return {stage: carrier level in dBm at the antenna that overloads it}."""
    levels, gain_before, held_down = {}, 0, 0
    for name, _, _, total_gain, _ in cascade(radio):
        if name in COMPRESSION:
            peak = COMPRESSION[name] - 20 * log10(1 + PEAK_MODULATION)
            levels[name] = peak - gain_before + held_down
        if name == CRYSTAL_FILTER:
            held_down = OFF_CHANNEL_KHZ[off_channel_khz]
        gain_before = total_gain
    chip = db((OVERLOAD_VOLTS / voltage_gain_to_chip(radio)) ** 2 / SYSTEM_OHM * 1000)
    return levels | {"Si4732": chip + held_down}


def chip_level(radio, antenna_dbm):
    """Return the level in dBµV at the Si4732, which is what it reports to software."""
    antenna_volts = sqrt(ratio(antenna_dbm) / 1000 * SYSTEM_OHM)
    return 20 * log10(antenna_volts * voltage_gain_to_chip(radio) * 1e6)


def performance(radio, added_noise=0):
    """Return (sensitivity in µV, lowest overload level in dBm, total noise figure in dB).

    added_noise is noise arriving at the antenna, in watts per hertz.
    """
    noise = cascade(radio)[-1][4]
    voltage_gain = voltage_gain_to_chip(radio)
    # The receiver chip's own noise per root hertz, worked back from its sensitivity.
    noise_bandwidth = 2 * 2000 / MODULATION**2
    chip_noise = radio.receiver_microvolts * 1e-6 / sqrt(ratio(26) * noise_bandwidth)
    source_noise = sqrt(THERMAL_NOISE * SYSTEM_OHM)
    factor = ratio(noise) + (chip_noise / (voltage_gain * source_noise)) ** 2
    factor += added_noise / THERMAL_NOISE
    carrier = ratio(WANTED_SNR_DB) * 2 * AUDIO_HZ / MODULATION**2 * THERMAL_NOISE * factor
    overload = min(overload_levels(radio).values())
    return sqrt(carrier * SYSTEM_OHM) * 1e6, overload, db(factor)


def overload_distance(overload_dbm, transmitter_watts=5, megahertz=127.5):
    """Metres within which a transmitter on the tuned channel overloads the receiver.

    Free space, clear view, and antennas with no gain at both ends.
    """
    path_loss = db(transmitter_watts * 1000) - overload_dbm
    return 10 ** ((path_loss + 27.55 - 20 * log10(megahertz)) / 20)


def level_at(metres, transmitter_watts=5, megahertz=127.5):
    """The inverse of overload_distance: dBm at the antenna from a transmitter this far away."""
    return db(transmitter_watts * 1000) + 27.55 - 20 * log10(megahertz) - 20 * log10(metres)


def sensitivity_near_handheld(radio, metres, off_channel_khz):
    """Sensitivity in µV while a handheld transmits off the channel with the most noise allowed.

    Its noise falls on our channel, where no filter can remove it. The local oscillator's own
    noise does the same and is left out, because no figure for the Si5351A was found.
    """
    if off_channel_khz == 25:
        noise = NEXT_CHANNEL_DB - db(2 * AUDIO_HZ)
    else:
        noise = TRANSMITTER_NOISE_DB_HZ
    return performance(radio, ratio(level_at(metres) + noise) / 1000)[0]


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


def for_radio_board(radio):
    return replace(radio, filter_first=True, if_amplifier=(RADIO_BOARD_IF_GAIN, 2.5))


RADIO_BOARD = for_radio_board(TYPICAL)
RADIO_BOARD_CASES = {name: for_radio_board(radio) for name, radio in CASES.items()}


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


def main(typical, cases):
    print("Gain and noise, typical parts, dB")
    print(f"{'':24}{'gain':>7}{'noise':>7}{'total gain':>12}{'total noise':>13}")
    for name, gain, noise, total_gain, total_noise in cascade(typical):
        print(f"{name:24}{gain:7.1f}{noise:7.1f}{total_gain:12.1f}{total_noise:13.1f}")

    print(f"\nSensitivity for {WANTED_SNR_DB} dB S/N, {MODULATION:.0%} AM, and overload level")
    for name, radio in cases.items():
        for label, case in (
            ("high gain", radio),
            ("low gain", low_gain(radio)),
            ("high gain, no IF amp", replace(radio, if_amplifier=None)),
        ):
            microvolts, overload, noise = performance(case)
            print(
                f"{name:43}{label:23}{microvolts:6.2f} µV {overload:5.0f} dBm, NF {noise:4.1f} dB"
            )

    print("\nWhere overload starts: level at the antenna, and distance to a 5 W handheld")
    for label, case in (("High gain", typical), ("Low gain", low_gain(typical))):
        for stage, level in overload_levels(case).items():
            print(f"{label:11}{stage:22}{level:6.1f} dBm {overload_distance(level):6.0f} m")

    print("\nThe same handheld on other channels: first overload, and weakest usable signal")
    for offset in OFF_CHANNEL_KHZ:
        for label, case in (("High gain", typical), ("Low gain", low_gain(typical))):
            levels = overload_levels(case, offset)
            stage = min(levels, key=levels.get)
            line = f"{offset:5} kHz off  {label:10}{stage:22}{levels[stage]:6.1f} dBm"
            line += f" {overload_distance(levels[stage]):5.0f} m"
            if offset:
                near = (sensitivity_near_handheld(case, metres, offset) for metres in (100, 600))
                line += "   {:.1f} µV with it at 100 m, {:.1f} µV at 600 m".format(*near)
            print(line)

    print("\nOne bandpass filter's loss in dB, nominal and with part tolerances")
    frequencies = (88, 100, 108, *BAND_MHZ, *(f + 2 * IF_MHZ for f in BAND_MHZ))
    for f, (least, most) in worst_losses(Bandpass(), frequencies).items():
        print(f"{f:6.1f} MHz {Bandpass().loss(f):6.1f}   {least:.1f} to {most:.1f}")


if __name__ == "__main__":
    # "radio" is the USB radio board. Without it, sensor board Rev C.
    if sys.argv[1:] == ["radio"]:
        main(RADIO_BOARD, RADIO_BOARD_CASES)
    else:
        main(TYPICAL, CASES)
