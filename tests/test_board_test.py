import board_test
import pytest
from expander import Expander
from fake_bus import FakeBus


def no_sleep(seconds):
    pass


def test_sensor_found():
    assert board_test.check_sensor(FakeBus())[0]


def test_wrong_chip_is_reported():
    passed, message = board_test.check_sensor(FakeBus(sensor_id=0x58))
    assert not passed
    assert "0x58" in message


def test_silent_board_is_reported_not_raised():
    results = board_test.run_checks(FakeBus(sensor_id=None, expander=False), None, None)
    assert {name: passed for name, (passed, _) in results.items()} == {
        "Sensor": False,
        "Expander": False,
    }


@pytest.mark.parametrize(
    ("answer", "expected"), [("y", True), (" Y ", True), ("n", False), ("", False)]
)
def test_light_needs_a_clear_yes(answer, expected):
    bus = FakeBus()
    expander = Expander(bus)
    expander.start_lights()
    bus.lit_history.clear()
    passed, _ = board_test.check_light("ADS-B", expander, lambda question: answer, no_sleep)
    assert bus.lit_history == [0b010, 0] * 5
    assert passed is expected


def test_button_press_is_seen():
    bus = FakeBus()

    def press(seconds):
        bus.button_down = True

    assert board_test.check_button(Expander(bus), lambda text: None, press)[0]


def test_button_not_pressed():
    assert not board_test.check_button(Expander(FakeBus()), lambda text: None, no_sleep)[0]


def test_button_stuck_down():
    bus = FakeBus()
    bus.button_down = True
    assert not board_test.check_button(Expander(bus), lambda text: None, no_sleep)[0]
