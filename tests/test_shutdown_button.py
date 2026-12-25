import pytest
from expander import Expander
from fake_bus import FakeBus
from shutdown_button import HoldDetector, wait_for_hold


class Finished(Exception):
    """Raised when the simulated time runs out."""


def run(button_down, answers=lambda now: True, seconds=10):
    """Run the service against a simulated button. Return (shutdown time, log lines)."""
    bus = FakeBus()
    now = 0.0
    lines = []

    def update_bus():
        bus.button_down = button_down(now)
        bus.expander = answers(now)

    def sleep(duration):
        nonlocal now
        now += duration
        if now > seconds:
            raise Finished
        update_bus()

    update_bus()
    try:
        wait_for_hold(Expander(bus), HoldDetector(), lines.append, lambda: now, sleep)
    except Finished:
        return None, lines
    assert not bus.lit_history, "the service must not write to the expander"
    return now, lines


def test_holding_shuts_down_after_one_second():
    shutdown, _ = run(lambda now: now >= 2)
    assert shutdown == pytest.approx(3, abs=0.15)


def test_a_tap_does_nothing():
    assert run(lambda now: 2 <= now < 2.5)[0] is None


def test_two_short_presses_do_not_add_up():
    assert run(lambda now: 2 <= now < 2.7 or 3 <= now < 3.7)[0] is None


def test_never_pressed():
    assert run(lambda now: False)[0] is None


def test_button_stuck_down_from_the_start_is_ignored():
    assert run(lambda now: True)[0] is None


def test_button_works_after_a_stuck_start_is_released():
    shutdown, _ = run(lambda now: now < 2 or now >= 4)
    assert shutdown == pytest.approx(5, abs=0.15)


def test_lost_board_is_logged_once_and_does_not_shut_down():
    shutdown, lines = run(lambda now: now >= 2, answers=lambda now: not 2.5 <= now < 4)
    assert shutdown == pytest.approx(5, abs=0.15)  # the hold counts again from 4
    assert len(lines) == 2
