"""Raspberry Pi access for board_test.py. Needs python3-smbus2 and python3-gpiozero."""

from gpiozero import LED, Button
from smbus2 import SMBus

I2C_BUS = 1  # header pins 3 and 5


def read_register(address, register):
    with SMBus(I2C_BUS) as bus:
        return bus.read_byte_data(address, register)


def blink(pin):
    with LED(pin) as light:
        light.blink(on_time=0.2, off_time=0.2, n=5, background=False)


def open_button(pin):
    return Button(pin, pull_up=True)
