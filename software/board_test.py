#!/usr/bin/env python3
"""Bring-up test for sensor board Rev A on a Raspberry Pi.

Not yet run on real hardware. See docs/bring-up.md for the setup. Run it before
adding the gpio-shutdown overlay, which takes over the button's pin.
"""

SENSOR_ADDRESS = 0x76
CHIP_ID_REGISTER = 0xD0
BME280_CHIP_ID = 0x60

LIGHT_PINS = {"ADS-B": 22, "RADIO": 27}  # GPIO numbers, not header pin numbers
BUTTON_PIN = 17
BUTTON_TIMEOUT_SECONDS = 15


def check_sensor(read_register):
    """Return (passed, message)."""
    try:
        chip_id = read_register(SENSOR_ADDRESS, CHIP_ID_REGISTER)
    except OSError as error:
        return False, f"no answer at I2C address 0x{SENSOR_ADDRESS:02x} ({error})"
    if chip_id != BME280_CHIP_ID:
        return False, f"chip id is 0x{chip_id:02x}, expected 0x{BME280_CHIP_ID:02x}"
    return True, "BME280 found"


def check_light(name, pin, blink, ask):
    blink(pin)
    if ask(f"Did only the {name} light blink 5 times? [y/n] ").strip().lower() == "y":
        return True, "seen by the operator"
    return False, "not seen by the operator"


def check_button(button, tell):
    if button.is_pressed:
        return False, "reads as pressed before anyone pressed it"
    tell(f"Press SHUTDOWN within {BUTTON_TIMEOUT_SECONDS} seconds")
    if button.wait_for_press(BUTTON_TIMEOUT_SECONDS):
        return True, "press seen"
    return False, "no press seen"


def main():
    # Imported here so the checks above can be tested without a Pi.
    from pi_hardware import blink, open_button, read_register

    results = {"Sensor": check_sensor(read_register)}
    for name, pin in LIGHT_PINS.items():
        results[f"{name} light"] = check_light(name, pin, blink, input)
    results["Button"] = check_button(open_button(BUTTON_PIN), print)

    for name, (passed, message) in results.items():
        print(f"{name}: {'PASS' if passed else 'FAIL'}, {message}")
    raise SystemExit(not all(passed for passed, _ in results.values()))


if __name__ == "__main__":
    main()
