import board_test
import pytest


def test_sensor_found():
    registers = {(0x76, 0xD0): 0x60}
    passed, _ = board_test.check_sensor(lambda address, register: registers[address, register])
    assert passed


def test_wrong_chip_is_reported():
    passed, message = board_test.check_sensor(lambda address, register: 0x58)
    assert not passed
    assert "0x58" in message


def test_silent_sensor_is_reported_not_raised():
    def no_answer(address, register):
        raise OSError(121, "Remote I/O error")

    passed, message = board_test.check_sensor(no_answer)
    assert not passed
    assert "0x76" in message


@pytest.mark.parametrize(
    ("answer", "expected"), [("y", True), (" Y ", True), ("n", False), ("", False)]
)
def test_light_needs_a_clear_yes(answer, expected):
    blinked = []
    passed, _ = board_test.check_light("ADS-B", 22, blinked.append, lambda question: answer)
    assert blinked == [22]
    assert passed is expected


class FakeButton:
    def __init__(self, is_pressed, press_arrives):
        self.is_pressed = is_pressed
        self.press_arrives = press_arrives

    def wait_for_press(self, timeout):
        return self.press_arrives


@pytest.mark.parametrize(
    ("is_pressed", "press_arrives", "expected"),
    [(False, True, True), (False, False, False), (True, True, False)],
)
def test_button(is_pressed, press_arrives, expected):
    passed, _ = board_test.check_button(FakeButton(is_pressed, press_arrives), lambda text: None)
    assert passed is expected


def test_pins_match_the_board():
    from parts import load_design

    _, parts = load_design()
    nets = {net for net in parts["J1"].pins.values() if net}
    assert f"BTN_GPIO{board_test.BUTTON_PIN}" in nets
    assert f"ADSB_GPIO{board_test.LIGHT_PINS['ADS-B']}" in nets
    assert f"RADIO_GPIO{board_test.LIGHT_PINS['RADIO']}" in nets
