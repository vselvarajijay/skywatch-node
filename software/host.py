"""Find the I2C bus on header pins 3 and 5 of the computer this runs on."""

from pathlib import Path

MODEL_FILE = Path("/proc/device-tree/model")

# Raspberry Pi: "Using I2C on Raspberry Pi SBCs", RP-010076-WP, I2C1 on GPIO 2 and 3.
# Jetson: NVIDIA's carrier board specification SP-11324-001, table 3-3, puts the
# pins on controller I2C8 (GP16_I2C8_DAT). Linux's tegra234.dtsi names that
# controller, gen8_i2c, bus 7. Untested on real hardware.
I2C_BUSES = {
    "Raspberry Pi 5": 1,
    "Jetson Orin Nano": 7,
}


def i2c_bus_for(model):
    for name, bus in I2C_BUSES.items():
        if name in model:
            return bus
    raise ValueError(f"unknown computer {model!r}. Give the I2C bus with --bus.")


def i2c_bus():
    # The device tree ends its text with a zero byte.
    model = MODEL_FILE.read_text().rstrip("\0") if MODEL_FILE.exists() else ""
    return i2c_bus_for(model)
