#!/usr/bin/env python3
"""Bring-up test for sensor board Rev B on a Raspberry Pi 5 or Jetson Orin Nano.

Not yet run on real hardware. See docs/bring-up.md for the setup.
"""

import argparse
import time

import host
from expander import ADDRESS as EXPANDER_ADDRESS
from expander import LIGHTS, Expander

SENSOR_ADDRESS = 0x76
CHIP_ID_REGISTER = 0xD0
BME280_CHIP_ID = 0x60

BLINKS = 5
BLINK_SECONDS = 0.2
BUTTON_TIMEOUT_SECONDS = 15
BUTTON_POLL_SECONDS = 0.05


def check_sensor(bus):
    """Return (passed, message)."""
    try:
        chip_id = bus.read_byte_data(SENSOR_ADDRESS, CHIP_ID_REGISTER)
    except OSError as error:
        return False, f"no answer at I2C address 0x{SENSOR_ADDRESS:02x} ({error})"
    if chip_id != BME280_CHIP_ID:
        return False, f"chip id is 0x{chip_id:02x}, expected 0x{BME280_CHIP_ID:02x}"
    return True, "BME280 found"


def check_expander(expander):
    try:
        expander.start_lights()
    except OSError as error:
        return False, f"no answer at I2C address 0x{EXPANDER_ADDRESS:02x} ({error})"
    return True, "TCA9536 answers"


def check_light(name, expander, ask, sleep=time.sleep):
    for _ in range(BLINKS):
        expander.set_light(name, True)
        sleep(BLINK_SECONDS)
        expander.set_light(name, False)
        sleep(BLINK_SECONDS)
    if ask(f"Did only the {name} light blink {BLINKS} times? [y/n] ").strip().lower() == "y":
        return True, "seen by the operator"
    return False, "not seen by the operator"


def check_button(expander, tell, sleep=time.sleep):
    if expander.button_is_pressed():
        return False, "reads as pressed before anyone pressed it"
    tell(f"Press SHUTDOWN within {BUTTON_TIMEOUT_SECONDS} seconds")
    for _ in range(round(BUTTON_TIMEOUT_SECONDS / BUTTON_POLL_SECONDS)):
        if expander.button_is_pressed():
            return True, "press seen"
        sleep(BUTTON_POLL_SECONDS)
    return False, "no press seen"


def run_checks(bus, ask, tell, sleep=time.sleep):
    """Return {check name: (passed, message)}."""
    expander = Expander(bus)
    results = {"Sensor": check_sensor(bus), "Expander": check_expander(expander)}
    if results["Expander"][0]:  # without it there are no lights or button to test
        for name in LIGHTS:
            results[f"{name} light"] = check_light(name, expander, ask, sleep)
        results["Button"] = check_button(expander, tell, sleep)
    return results


def main():
    from smbus2 import SMBus  # here so the checks can be tested without it

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bus", type=int, help="I2C bus number, found from the model if absent")
    args = parser.parse_args()

    with SMBus(host.i2c_bus() if args.bus is None else args.bus) as bus:
        results = run_checks(bus, input, print)
    for name, (passed, message) in results.items():
        print(f"{name}: {'PASS' if passed else 'FAIL'}, {message}")
    raise SystemExit(not all(passed for passed, _ in results.values()))


if __name__ == "__main__":
    main()
