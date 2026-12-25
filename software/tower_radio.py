#!/usr/bin/env python3
"""Tune the tower radio on sensor board Rev C and record it. Receive only.

    python3 tower_radio.py 118.300 --seconds 60 --output tower.wav

It starts at high gain and drops to low gain while a signal is strong.

Not yet run on real hardware. See docs/tower-radio.md for the audio setup.
"""

import argparse
import signal
import subprocess
import time
from fractions import Fraction

import host
from expander import Expander

BAND_MHZ = (118, 137)
IF_HZ = 21_400_000  # the crystal filter's centre
CRYSTAL_HZ = 27_000_000
SAMPLE_RATE = 48_000
AUDIO_DEVICE = "hw:CARD=skywatch"

# Levels the receiver chip reports, in dBµV. Calculated in scripts/radio_budget.py, not measured.
# At high gain, STRONG is 13 dB below the level where the IF amplifier overloads. The low gain
# setting takes off 30 dB, so WEAK is 6 dB below the same signal and the gain does not flutter.
STRONG = 95
WEAK = 58
LEVEL_CHECK_SECONDS = 0.1
WEAK_CHECKS = 5  # in a row, before going back to high gain


class ClockChip:
    """Si5351A. Output 0 is the local oscillator, output 1 is the receiver's 32.768 kHz clock.

    Registers and equations: Skyworks AN619.
    """

    ADDRESS = 0x60
    STATUS, OUTPUTS_OFF, CONTROL = 0, 3, 16
    PLL_A, PLL_B, DIVIDER_0, DIVIDER_1 = 26, 34, 42, 50
    PLL_RESET, CRYSTAL_LOAD = 177, 183

    REFERENCE_HZ = 32_768
    REFERENCE_R = 128  # the last divider, because the first ones cannot go this low
    REFERENCE_DIVIDER = 200

    def __init__(self, bus):
        self.bus = bus

    def _write(self, register, *values):
        for offset, value in enumerate(values):
            self.bus.write_byte_data(self.ADDRESS, register + offset, value)

    def _write_ratio(self, register, ratio, flags=0):
        """Write a divider or multiplier of a + b/c."""
        ratio = Fraction(ratio).limit_denominator(1_048_575)
        a, (b, c) = int(ratio), (ratio % 1).as_integer_ratio()
        if flags & 0x0C:  # divide by 4 has its own setting
            p1, p2, p3 = 0, 0, 1
        else:
            p1 = 128 * a + 128 * b // c - 512
            p2 = 128 * b - c * (128 * b // c)
            p3 = c
        self._write(
            register,
            *(p3 >> 8 & 0xFF, p3 & 0xFF, flags | p1 >> 16 & 0x03, p1 >> 8 & 0xFF, p1 & 0xFF),
            *((p3 >> 16 & 0x0F) << 4 | p2 >> 16 & 0x0F, p2 >> 8 & 0xFF, p2 & 0xFF),
        )

    def start(self, oscillator_hz):
        while self.bus.read_byte_data(self.ADDRESS, self.STATUS) & 0x80:
            time.sleep(0.001)  # it is still starting
        self._write(self.OUTPUTS_OFF, 0xFF)
        self._write(self.CRYSTAL_LOAD, 0b11010010)  # 10 pF, what the crystal needs

        # The internal oscillator must stay within 600 to 900 MHz. Only divide-by-4
        # is allowed above 150 MHz.
        divider = 4 if oscillator_hz > 150_000_000 else 6
        self._write_ratio(self.PLL_A, oscillator_hz * divider / Fraction(CRYSTAL_HZ))
        self._write_ratio(self.DIVIDER_0, divider, flags=0x0C if divider == 4 else 0)

        reference = self.REFERENCE_HZ * self.REFERENCE_R * self.REFERENCE_DIVIDER
        self._write_ratio(self.PLL_B, Fraction(reference, CRYSTAL_HZ))
        self._write_ratio(self.DIVIDER_1, self.REFERENCE_DIVIDER, flags=0b111 << 4)

        # Whole-number dividers, own divider as the source. Output 0 at full drive for the
        # mixer, output 1 from PLL B at the lowest drive, output 2 off.
        self._write(self.CONTROL, 0b01001111, 0b01101100, 0b10000000)
        self._write(self.PLL_RESET, 0b10100000)
        self._write(self.OUTPUTS_OFF, 0b11111100)

    def stop(self):
        self._write(self.OUTPUTS_OFF, 0xFF)


class Receiver:
    """Si4732 in its AM mode, tuned to the intermediate frequency. Commands: Skyworks AN332."""

    ADDRESS = 0x11
    POWER_UP, SET_PROPERTY, GET_INT_STATUS = 0x01, 0x12, 0x14
    OUTPUTS_ON, OUTPUT_LEVELS = 0x80, 0x81
    # GPO2 switches the 30 dB pad in when high. A resistor holds it low until then. GPO1 is
    # not connected. AN332 asks for both to be driven, not left floating.
    GPO1, GPO2 = 1 << 1, 1 << 2
    TUNE, SIGNAL_QUALITY = 0x40, 0x43
    AM_FROM_EXTERNAL_CLOCK, DIGITAL_AUDIO_ON_SHARED_PINS = 0x01, 0x0B
    PROPERTIES = {
        0x0102: 0x0000,  # I2S, 16 bits
        0x0201: 32_768,  # reference clock, Hz
        0x0202: 1,  # not divided
        0x3102: 0,  # 6 kHz audio filter, the widest
        0x4000: 63,  # full volume
    }
    AUDIO_SAMPLE_RATE = 0x0104
    TIMEOUT_SECONDS = 1

    def __init__(self, bus, read):
        self.bus = bus
        self.read = read  # read(address, count) returns that many bytes

    def _wait(self, flag):
        deadline = time.monotonic() + self.TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            status = self.read(self.ADDRESS, 1)[0]
            if status & 0x40:
                raise RuntimeError("the receiver rejected a command")
            if status & flag:
                return
            time.sleep(0.001)
        raise TimeoutError("the receiver did not answer")

    def _command(self, command, *arguments):
        if arguments:
            self.bus.write_i2c_block_data(self.ADDRESS, command, list(arguments))
        else:
            self.bus.write_byte(self.ADDRESS, command)
        self._wait(0x80)

    def _set(self, name, value):
        self._command(self.SET_PROPERTY, 0, *name.to_bytes(2, "big"), *value.to_bytes(2, "big"))

    def start(self):
        self._command(self.POWER_UP, self.AM_FROM_EXTERNAL_CLOCK, self.DIGITAL_AUDIO_ON_SHARED_PINS)
        self.set_low_gain(False)
        self._command(self.OUTPUTS_ON, self.GPO1 | self.GPO2)
        for name, value in self.PROPERTIES.items():
            self._set(name, value)

    def set_low_gain(self, on):
        self._command(self.OUTPUT_LEVELS, self.GPO2 if on else 0)

    def tune(self, hertz):
        # The last two bytes set the smallest input capacitor, as AN332 asks for short wave.
        self._command(self.TUNE, 0, *(hertz // 1000).to_bytes(2, "big"), 0, 1)
        deadline = time.monotonic() + self.TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            self._command(self.GET_INT_STATUS)
            if self.read(self.ADDRESS, 1)[0] & 0x01:
                return
            time.sleep(0.01)
        raise TimeoutError("the receiver did not finish tuning")

    def set_audio(self, on):
        """The Pi must be sending its audio clocks whenever this is on."""
        self._set(self.AUDIO_SAMPLE_RATE, SAMPLE_RATE if on else 0)

    def signal(self):
        """Return (level in dBµV at the chip, signal-to-noise ratio in dB)."""
        self._command(self.SIGNAL_QUALITY, 0)
        return tuple(self.read(self.ADDRESS, 6)[4:6])


class GainControl:
    """Choose low gain for strong signals. mode is "auto", "high" or "low"."""

    def __init__(self, receiver, mode):
        self.receiver, self.mode = receiver, mode
        self.low = mode == "low"
        self.weak_checks = 0
        receiver.set_low_gain(self.low)

    def update(self, level):
        if self.mode != "auto":
            return
        self.weak_checks = self.weak_checks + 1 if self.low and level < WEAK else 0
        if not self.low and level >= STRONG or self.weak_checks >= WEAK_CHECKS:
            self.low = not self.low
            self.weak_checks = 0
            self.receiver.set_low_gain(self.low)


def frequency_hz(text):
    """Read a frequency in MHz, exactly, and refuse anything outside the airband."""
    try:
        megahertz = Fraction(text)
    except (ValueError, ZeroDivisionError):
        raise argparse.ArgumentTypeError(f"{text!r} is not a frequency in MHz") from None
    if not BAND_MHZ[0] <= megahertz <= BAND_MHZ[1]:
        raise argparse.ArgumentTypeError(f"use {BAND_MHZ[0]} to {BAND_MHZ[1]} MHz")
    return megahertz * 1_000_000


def start_capture(path):
    command = ["arecord", "-D", AUDIO_DEVICE, "-f", "S16_LE", "-r", str(SAMPLE_RATE), "-c", "2"]
    return subprocess.Popen([*command, path])


def record(
    bus, read, channel_hz, seconds, path, gain="auto", capture=start_capture, sleep=time.sleep
):
    """Tune, record and shut down again. Return (level, quality, share of time at low gain)."""
    expander, clock, receiver = Expander(bus), ClockChip(bus), Receiver(bus, read)
    expander.set_radio_reset(True)
    # The mixer's output is the oscillator minus the channel.
    clock.start(channel_hz + IF_HZ)
    sleep(0.01)
    try:
        expander.set_radio_reset(False)
        sleep(0.01)
        receiver.start()
        sleep(0.5)  # AN332, before the first tune
        receiver.tune(IF_HZ)
        recorder = capture(path)
        try:
            sleep(0.5)  # until the audio clocks run
            if recorder.poll() is not None:
                raise RuntimeError("arecord stopped. Is the audio overlay set up?")
            receiver.set_audio(True)
            try:
                control = GainControl(receiver, gain)
                checks = max(1, round(seconds / LEVEL_CHECK_SECONDS))
                checks_at_low_gain = 0
                for _ in range(checks):
                    level, quality = receiver.signal()
                    control.update(level)
                    checks_at_low_gain += control.low
                    sleep(LEVEL_CHECK_SECONDS)
                return level, quality, checks_at_low_gain / checks
            finally:
                receiver.set_audio(False)
        finally:
            recorder.send_signal(signal.SIGINT)  # lets arecord finish the file
            recorder.wait()
    finally:
        expander.set_radio_reset(True)
        clock.stop()


def main():
    from smbus2 import SMBus, i2c_msg  # here so the rest can be tested without it

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("frequency", type=frequency_hz, help="carrier frequency in MHz")
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--output", default="tower.wav")
    parser.add_argument(
        "--gain",
        choices=("auto", "high", "low"),
        default="auto",
        help="use low if a strong transmitter on another channel drowns this one",
    )
    parser.add_argument("--bus", type=int, help="I2C bus number, found from the model if absent")
    args = parser.parse_args()

    with SMBus(host.i2c_bus() if args.bus is None else args.bus) as bus:

        def read(address, count):
            message = i2c_msg.read(address, count)
            bus.i2c_rdwr(message)
            return list(message)

        level, quality, low = record(
            bus, read, args.frequency, args.seconds, args.output, args.gain
        )
    print(f"{args.output}: level {level} dBµV at the receiver chip, signal-to-noise {quality} dB")
    print(f"low gain for {low:.0%} of the recording")


if __name__ == "__main__":
    main()
