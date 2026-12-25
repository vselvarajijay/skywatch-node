"""The firmware's push-to-talk rules and clock settings, compiled for this computer."""

import ctypes
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import tower_radio
from parts import HARDWARE_DIR, load_design

FIRMWARE = Path(__file__).resolve().parents[1] / "firmware/radio-board"
_, PARTS = load_design(HARDWARE_DIR.parent / "radio-board/parts.json")
IDLE, ARMED, KEYED = range(3)


class Ptt(ctypes.Structure):
    _fields_ = [
        ("state", ctypes.c_int),
        ("token", ctypes.c_uint16),
        ("since_ms", ctypes.c_uint32),
        ("last_hold_ms", ctypes.c_uint32),
        ("released_ms", ctypes.c_uint32),
        ("has_keyed", ctypes.c_bool),
    ]


@pytest.fixture(scope="module")
def firmware(tmp_path_factory):
    compiler = shutil.which("cc")
    if not compiler:
        pytest.skip("no C compiler")
    library = tmp_path_factory.mktemp("firmware") / "firmware.so"
    sources = [FIRMWARE / "ptt.c", FIRMWARE / "si5351.c"]
    flags = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC"]
    subprocess.run([compiler, *flags, "-o", library, *sources], check=True)
    loaded = ctypes.CDLL(str(library))
    loaded.ptt_arm.restype = ctypes.c_uint16
    loaded.ptt_hold.restype = loaded.ptt_update.restype = ctypes.c_bool
    loaded.si5351_setup.restype = ctypes.c_size_t
    return loaded


class Talker:
    def __init__(self, firmware, start_ms=5000):
        self.firmware, self.ptt, self.now = firmware, Ptt(), start_ms
        firmware.ptt_init(ctypes.byref(self.ptt))

    def arm(self, random=1234):
        return self.firmware.ptt_arm(ctypes.byref(self.ptt), self.now & 0xFFFFFFFF, random)

    def hold(self, token):
        return self.firmware.ptt_hold(ctypes.byref(self.ptt), self.now & 0xFFFFFFFF, token)

    def closed(self, connected=True):
        now = self.now & 0xFFFFFFFF
        return self.firmware.ptt_update(ctypes.byref(self.ptt), now, connected)

    def keep_talking(self, token, milliseconds):
        """Hold every 100 ms. Return how long the contact stayed closed."""
        start = self.now
        while self.now - start < milliseconds:
            self.hold(token)
            if not self.closed():
                break
            self.now += 100
        return self.now - start


@pytest.fixture
def talker(firmware):
    return Talker(firmware)


def test_contact_is_open_at_start_and_when_only_armed(talker):
    assert not talker.closed()
    assert talker.arm()
    assert not talker.closed()


def test_contact_needs_the_right_token(talker):
    token = talker.arm()
    assert not talker.hold(token + 1) and not talker.closed()
    assert talker.hold(token) and talker.closed()


def test_hold_without_arming_does_nothing(talker):
    assert not talker.hold(0) and not talker.hold(1234)
    assert not talker.closed()


def test_an_unused_token_expires(talker):
    token = talker.arm()
    talker.now += 10_000
    assert not talker.hold(token)
    assert not talker.closed()


@pytest.mark.parametrize("update_first", (True, False))
def test_contact_opens_when_the_computer_goes_quiet_and_does_not_close_again(talker, update_first):
    token = talker.arm()
    talker.hold(token)
    talker.now += 299
    assert talker.closed()
    talker.now += 1
    if update_first:
        assert not talker.closed()
    assert not talker.hold(token)
    assert not talker.closed()


def test_contact_opens_when_usb_closes(talker):
    token = talker.arm()
    talker.hold(token)
    assert not talker.closed(connected=False)
    assert not talker.closed() and not talker.hold(token)


def test_one_transmission_ends_before_the_hardware_timer(talker):
    token = talker.arm()
    assert talker.keep_talking(token, 60_000) == 20_000
    assert talker.keep_talking(token, 1000) == 0


def test_a_used_token_never_works_again_even_if_the_random_number_repeats(talker):
    first = talker.arm(random=77)
    talker.hold(first)
    talker.firmware.ptt_release(ctypes.byref(talker.ptt), talker.now)
    talker.now += 5000
    second = talker.arm(random=77)
    assert second != first and not talker.hold(first) and talker.hold(second)


def test_there_is_a_pause_between_transmissions(talker):
    talker.hold(talker.arm(1))
    talker.firmware.ptt_release(ctypes.byref(talker.ptt), talker.now)
    token = talker.arm(2)
    talker.now += 999
    assert not talker.hold(token)
    talker.now += 1
    assert talker.hold(token)


def test_timing_survives_the_clock_wrapping(firmware):
    talker = Talker(firmware, start_ms=2**32 - 5000)
    assert talker.keep_talking(talker.arm(), 60_000) == 20_000


def test_software_limit_is_shorter_than_the_hardware_timer():
    limit = int(re.search(r"PTT_LIMIT_MS (\d+)", (FIRMWARE / "ptt.h").read_text())[1])
    assert limit / 1000 < min(hardware_cutoff_seconds())


def hardware_cutoff_seconds():
    """The shortest and longest cutoff, from the timer's parts and their tolerances.

    Nexperia gives a period of 2.5 RC, Texas Instruments about 2.2 RC. The output rises after
    8192 periods. 1 % resistor, 5 % capacitor.
    """
    assert PARTS["R62"].value == "130k" and PARTS["C80"].value == "10nF"
    rc = 130e3 * 10e-9
    return 8192 * 2.2 * rc * 0.99 * 0.95, 8192 * 2.5 * rc * 1.01 * 1.05


def test_hardware_timer_acts_within_30_seconds():
    shortest, longest = hardware_cutoff_seconds()
    assert 20 < shortest < longest < 30


class ClockBus:
    def __init__(self):
        self.registers = {}

    def read_byte_data(self, address, register):
        return 0

    def write_byte_data(self, address, register, value):
        self.registers[register] = value


class Write(ctypes.Structure):
    _fields_ = [("reg", ctypes.c_uint8), ("value", ctypes.c_uint8)]


@pytest.mark.parametrize("khz", (118_000, 118_025, 121_500, 125_000, 128_575, 128_625, 137_000))
def test_clock_chip_gets_the_same_registers_as_from_the_rev_c_software(firmware, khz):
    oscillator = khz * 1000 + tower_radio.IF_HZ
    writes = (Write * 40)()
    count = firmware.si5351_setup(ctypes.c_uint32(oscillator), writes)
    assert count <= 40
    bus = ClockBus()
    tower_radio.ClockChip(bus).start(oscillator)
    assert {write.reg: write.value for write in writes[:count]} == bus.registers


def test_pin_numbers_match_the_board():
    gpio = {**{i + 2: i for i in range(8)}, **{i + 11: i + 8 for i in range(8)}}
    gpio |= {i + 27: i + 16 for i in range(6)} | {i + 34: i + 22 for i in range(4)} | {38: 26}
    on_board = {net: gpio[int(p)] for p, net in PARTS["U22"].pins.items() if int(p) in gpio and net}
    text = (FIRMWARE / "pins.h").read_text()
    in_code = {name: int(number) for name, number in re.findall(r"#define PIN_(\w+) (\d+)", text)}
    assert in_code == on_board
