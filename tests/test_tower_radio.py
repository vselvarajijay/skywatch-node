import argparse
import signal
from fractions import Fraction

import pytest
import tower_radio
from expander import ADDRESS as EXPANDER
from expander import CONFIGURATION_REGISTER, OUTPUT_REGISTER, RADIO_RESET
from fake_bus import FakeBus
from tower_radio import ClockChip, Receiver, frequency_hz


class RadioBus(FakeBus):
    """Adds the clock chip and the receiver, and keeps one log of everything in order."""

    def __init__(self):
        super().__init__()
        self.clock, self.log, self.properties, self.reply = {}, [], {}, [0x80]

    def read_byte_data(self, address, register):
        return 0 if address == ClockChip.ADDRESS else super().read_byte_data(address, register)

    def write_byte_data(self, address, register, value):
        assert 0 <= value <= 0xFF
        if address == ClockChip.ADDRESS:
            self.clock[register] = value
            self.log.append(("clock", register, value))
            return
        super().write_byte_data(address, register, value)
        self.log.append(("reset", self.in_reset()))

    def in_reset(self):
        floating = self.registers[CONFIGURATION_REGISTER] & RADIO_RESET
        return bool(floating) or not self.registers[OUTPUT_REGISTER] & RADIO_RESET

    def write_byte(self, address, command):
        self.receive(address, command, [])

    def write_i2c_block_data(self, address, command, data):
        assert data, "an empty block is not portable between I2C drivers"
        self.receive(address, command, data)

    def receive(self, address, command, data):
        assert address == Receiver.ADDRESS and not self.in_reset()
        self.log.append(("receiver", command, tuple(data)))
        if command == Receiver.SET_PROPERTY:
            name, value = int.from_bytes(data[1:3], "big"), int.from_bytes(data[3:5], "big")
            self.properties[name] = value
            if name == Receiver.AUDIO_SAMPLE_RATE:
                self.log.append(("audio", value))
        self.reply = {
            Receiver.GET_INT_STATUS: [0x81],
            Receiver.SIGNAL_QUALITY: [0x80, 0, 0, 0, 33, 20],
        }.get(command, [0x80])

    def read(self, address, count):
        assert address == Receiver.ADDRESS
        return self.reply[:count]


class FakeRecorder:
    def __init__(self, bus, running=True):
        self.bus, self.running = bus, running
        bus.log.append(("capture", "start"))

    def poll(self):
        return None if self.running else 1

    def send_signal(self, number):
        assert number == signal.SIGINT
        self.bus.log.append(("capture", "stop"))

    def wait(self):
        pass


def ratio(registers, first):
    """Work a divider back out of the registers with the equations in AN619."""
    r = [registers[first + i] for i in range(8)]
    if r[2] & 0x0C:
        return Fraction(4)
    p3 = (r[5] >> 4) << 16 | r[0] << 8 | r[1]
    p1 = (r[2] & 0x03) << 16 | r[3] << 8 | r[4]
    p2 = (r[5] & 0x0F) << 16 | r[6] << 8 | r[7]
    return (p1 + 512 + Fraction(p2, p3)) / 128


def outputs(clock):
    pll_a = tower_radio.CRYSTAL_HZ * ratio(clock, ClockChip.PLL_A)
    pll_b = tower_radio.CRYSTAL_HZ * ratio(clock, ClockChip.PLL_B)
    last_divider = 1 << (clock[ClockChip.DIVIDER_1 + 2] >> 4 & 0x07)
    reference = pll_b / ratio(clock, ClockChip.DIVIDER_1) / last_divider
    return pll_a, pll_b, pll_a / ratio(clock, ClockChip.DIVIDER_0), reference


@pytest.mark.parametrize("text", ["118", "121.5", "128.59", "128.6", "128.625", "135.0", "137"])
def test_oscillator_is_exact_and_within_the_chip_limits(text):
    bus = RadioBus()
    wanted = frequency_hz(text) + tower_radio.IF_HZ
    ClockChip(bus).start(wanted)
    pll_a, pll_b, oscillator, reference = outputs(bus.clock)
    assert abs(oscillator - wanted) < 1
    assert reference == 32_768
    assert 600e6 <= pll_a <= 900e6
    assert 600e6 <= pll_b <= 900e6


def test_channel_spacing_of_a_third_of_25_khz_is_exact():
    wanted = 118_000_000 + Fraction(25_000, 3) + tower_radio.IF_HZ
    bus = RadioBus()
    ClockChip(bus).start(wanted)
    assert outputs(bus.clock)[2] == wanted


@pytest.mark.parametrize("text", ["117.9", "137.1", "1090", "tower", "1/0"])
def test_other_frequencies_are_refused(text):
    with pytest.raises(argparse.ArgumentTypeError):
        frequency_hz(text)


def record(bus, **options):
    options = {"capture": lambda path: FakeRecorder(bus), "sleep": lambda seconds: None} | options
    return tower_radio.record(bus, bus.read, frequency_hz("118.3"), 1, "x.wav", **options)


def test_recording_order_follows_the_receiver_manual():
    bus = RadioBus()
    assert record(bus) == (33, 20)
    order = [entry for entry in bus.log if entry[0] in ("capture", "audio")]
    rate = tower_radio.SAMPLE_RATE
    # The clocks from the Pi must run before the output is on, and until it is off.
    assert order == [("capture", "start"), ("audio", rate), ("audio", 0), ("capture", "stop")]
    commands = [entry[1:] for entry in bus.log if entry[0] == "receiver"]
    assert commands[0] == (Receiver.POWER_UP, (0x01, 0x0B))
    assert (Receiver.TUNE, (0, *(21_400).to_bytes(2, "big"), 0, 1)) in commands
    assert bus.in_reset()
    assert bus.clock[ClockChip.OUTPUTS_OFF] == 0xFF


def test_reference_clock_runs_before_the_receiver_leaves_reset():
    bus = RadioBus()
    record(bus)
    running = bus.log.index(("clock", ClockChip.OUTPUTS_OFF, 0b11111100))
    assert running < bus.log.index(("reset", False))


def test_everything_is_switched_off_when_the_recorder_fails():
    bus = RadioBus()
    with pytest.raises(RuntimeError, match="arecord"):
        record(bus, capture=lambda path: FakeRecorder(bus, running=False))
    assert bus.in_reset()
    assert bus.clock[ClockChip.OUTPUTS_OFF] == 0xFF
    assert Receiver.AUDIO_SAMPLE_RATE not in bus.properties


def test_reset_leaves_the_lights_and_button_alone():
    bus = FakeBus()
    tower_radio.Expander(bus).set_radio_reset(True)
    assert bus.registers[CONFIGURATION_REGISTER] == 0xFF & ~RADIO_RESET
    assert bus.registers[OUTPUT_REGISTER] == 0xFF & ~RADIO_RESET
    assert EXPANDER == 0x41
