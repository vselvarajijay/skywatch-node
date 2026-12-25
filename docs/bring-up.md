# Bring-up

For a Raspberry Pi 5 with Rev A fitted. These steps have not been run on real hardware yet. Finish the multimeter checks in [assembly.md](assembly.md) first.

## 1. First power-on

Apply power and watch the PWR light. It should come on at once.

If it stays dark, or anything gets hot, unplug the Pi and repeat the multimeter checks.

## 2. Test the sensor, lights and button

```
sudo raspi-config nonint do_i2c 0
sudo apt install -y python3-smbus2 python3-gpiozero
python3 software/board_test.py
```

The first command turns I2C on. In `raspi-config`, 0 means enable.

The test reads the sensor's identity, blinks each light and waits for a button press. It prints PASS or FAIL for each and exits with an error if any failed.

| Failure | Look at |
|---|---|
| No answer at 0x76 | I2C enabled? Board fully seated? Solder on J1 pins 1, 3, 5 and U1 |
| Wrong chip id | A different sensor was fitted to U1 |
| Light not seen | LED direction, solder on its resistor |
| Button reads as pressed | Short around SW1, or the shutdown overlay is already active |

## 3. Turn on the shutdown button

Only after the test passes, because this takes over GPIO17. Add this line to `/boot/firmware/config.txt` and reboot:

```
dtoverlay=gpio-shutdown,gpio_pin=17
```

A press now shuts the Pi down cleanly. It cannot start the Pi again. This overlay is part of Raspberry Pi OS and is described in its [overlay reference](https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README).

## 4. Report the result

Please open an issue with what you saw, good or bad. Include the board maker, the assembler and any rotation they had to correct.
