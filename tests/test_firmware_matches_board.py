"""The firmware's pins and levels have to fit the board and the radio calculation."""

import re
from pathlib import Path

import radio_budget
from parts import load_design

FIRMWARE = Path(__file__).resolve().parents[1] / "firmware"
_, PARTS = load_design()

# ESP32-S3-WROOM-1 module pin -> GPIO, from table 3-1 of its datasheet.
GPIO = dict(
    zip(
        map(str, range(4, 40)),
        (4, 5, 6, 7, 15, 16, 17, 18, 8, 19, 20, 3, 46, 9, 10, 11, 12, 13, 14, 21, 47, 48, 45, 0)
        + (35, 36, 37, 38, 39, 40, 41, 42, 44, 43, 2, 1),
    )
)


def test_every_pin_is_where_the_firmware_expects_it():
    text = (FIRMWARE / "main/main/pins.h").read_text()
    firmware = {name: int(n) for name, n in re.findall(r"PIN_(\w+) = GPIO_NUM_(\d+)", text)}
    pins = PARTS["U40"].pins
    board = {net: GPIO[pin] for pin, net in pins.items() if pin in GPIO and net}
    assert firmware.items() <= board.items()
    # Connected, but the firmware has no use for them or the chip handles them itself.
    unused = {"BOOT_N", "CC1_SENSE", "CC2_SENSE", "USB_DM", "USB_DP", "S3_TXD", "S3_RXD"}
    assert board.keys() - firmware.keys() == unused


def test_gain_thresholds_fit_the_radio_calculation():
    text = (FIRMWARE / "core/voice.h").read_text()
    strong, weak = (int(re.search(rf"{name}_DBUV = (\d+)", text)[1]) for name in ("STRONG", "WEAK"))
    high = radio_budget.TYPICAL
    low = radio_budget.low_gain(high)
    limit = min(radio_budget.overload_levels(high).values())
    assert strong <= radio_budget.chip_level(high, limit) - 10
    assert weak <= radio_budget.chip_level(low, strong - radio_budget.chip_level(high, 0)) - 5


def test_hardware_hello_reports_the_board_under_test():
    revision, _ = load_design()
    main = (FIRMWARE / "main/main/main.cpp").read_text()
    assert re.findall(r"Hello\{\.hardware_revision = '(.)'\}", main) == [revision]
