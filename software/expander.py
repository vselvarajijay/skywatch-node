"""The TCA9536 that carries the lights and the button on sensor board Rev B.

Registers and power-up values: https://www.ti.com/lit/ds/symlink/tca9536.pdf
At power-up every pin is an input with a weak pull-up, so the lights are off.
"""

ADDRESS = 0x41

INPUT_REGISTER = 0x00
OUTPUT_REGISTER = 0x01
CONFIGURATION_REGISTER = 0x03  # 1 makes a pin an input

BUTTON = 1 << 0  # low when pressed
LIGHTS = {"ADS-B": 1 << 1, "RADIO": 1 << 2}  # low when lit


class Expander:
    def __init__(self, bus):
        self.bus = bus  # an smbus2.SMBus, or anything with the same two methods

    def _read(self, register):
        return self.bus.read_byte_data(ADDRESS, register)

    def _write(self, register, value):
        self.bus.write_byte_data(ADDRESS, register, value)

    def button_is_pressed(self):
        return not self._read(INPUT_REGISTER) & BUTTON

    def start_lights(self):
        """Take control of the lights, off. The button pin stays an input."""
        light_pins = sum(LIGHTS.values())
        # Set the level first. The other order could flash a light.
        self._write(OUTPUT_REGISTER, self._read(OUTPUT_REGISTER) | light_pins)
        self._write(CONFIGURATION_REGISTER, self._read(CONFIGURATION_REGISTER) & ~light_pins)

    def set_light(self, name, on):
        levels = self._read(OUTPUT_REGISTER)
        pin = LIGHTS[name]
        self._write(OUTPUT_REGISTER, levels & ~pin if on else levels | pin)
