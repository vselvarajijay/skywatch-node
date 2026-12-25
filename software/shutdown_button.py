#!/usr/bin/env python3
"""Shut the computer down when the SHUTDOWN button is held for one second.

Runs as a service, see shutdown-button.service. It only reads the expander, so
it never changes the lights. Not yet run on real hardware.
"""

import argparse
import subprocess
import time

import host
from expander import Expander

HOLD_SECONDS = 1.0
POLL_SECONDS = 0.1


class HoldDetector:
    """Decide when the button has been held long enough.

    A button that is already down at the start is ignored until it is released,
    so a stuck button or a short circuit cannot shut the computer down at every boot.
    """

    def __init__(self, hold_seconds=HOLD_SECONDS):
        self.hold_seconds = hold_seconds
        self.seen_released = False
        self.pressed_since = None

    def update(self, pressed, now):
        """Return True once the button has been held for long enough."""
        if not pressed:
            self.seen_released = True
            self.pressed_since = None
            return False
        if not self.seen_released:
            return False
        if self.pressed_since is None:
            self.pressed_since = now
        return now - self.pressed_since >= self.hold_seconds

    def forget(self):
        """Start again after a failed read. Only an unbroken hold counts."""
        self.pressed_since = None


def wait_for_hold(expander, detector, log, clock=time.monotonic, sleep=time.sleep):
    """Return when the button has been held. Keep trying if the board does not answer."""
    answering = True
    while True:
        try:
            pressed = expander.button_is_pressed()
        except OSError as error:
            if answering:  # say it once, not ten times a second
                log(f"The sensor board does not answer: {error}")
            answering = False
            detector.forget()
        else:
            if not answering:
                log("The sensor board answers again")
            answering = True
            if detector.update(pressed, clock()):
                return
        sleep(POLL_SECONDS)


def main():
    from smbus2 import SMBus  # here so the logic can be tested without it

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bus", type=int, help="I2C bus number, found from the model if absent")
    args = parser.parse_args()

    def log(text):
        print(text, flush=True)

    with SMBus(host.i2c_bus() if args.bus is None else args.bus) as bus:
        wait_for_hold(Expander(bus), HoldDetector(), log)
    log("Button held, shutting down")
    subprocess.run(["systemctl", "poweroff"], check=True)


if __name__ == "__main__":
    main()
