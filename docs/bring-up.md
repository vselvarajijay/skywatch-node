# Bring-up

For Rev B on a Raspberry Pi 5 or a Jetson Orin Nano Developer Kit. Jetson support is designed for, untested. These steps have not been run on real hardware yet. Finish the multimeter checks in [assembly.md](assembly.md) first.

## 1. First power-on

Apply power and watch the PWR light. It should come on at once.

If it stays dark, or anything gets hot, unplug the computer and repeat the multimeter checks.

The RADIO and ADS-B lights should stay off.

## 2. Test the sensor, lights and button

On a Raspberry Pi, turn I2C on first. In `raspi-config`, 0 means enable:

```
sudo raspi-config nonint do_i2c 0
```

On either computer:

```
sudo apt install -y python3-smbus2
sudo python3 software/board_test.py
```

The test finds the I2C bus from the computer's model: 1 on a Raspberry Pi 5, 7 on a Jetson Orin Nano. If the Jetson's numbering differs in your release, list the buses with `i2cdetect -l` from the `i2c-tools` package, and give the number with `--bus`.

The test reads the sensor's identity, checks the expander, blinks each light and waits for a button press. It prints PASS or FAIL for each and exits with an error if any failed.

| Failure | Look at |
|---|---|
| No answer at 0x76 | I2C enabled? Board fully seated? Solder on J1 pins 1, 3, 5 and U1 |
| No answer at 0x41 | Solder on U2 and C4, direction of U2 |
| Wrong chip id | A different sensor was fitted to U1 |
| Light not seen | LED direction, solder on its resistor |
| Button reads as pressed | Short around SW1 or C3 |

## 3. Turn on the shutdown button

Install the service after the test passes:

```
sudo mkdir -p /opt/skywatch-node
sudo cp software/expander.py software/host.py software/shutdown_button.py /opt/skywatch-node/
sudo cp software/shutdown-button.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now shutdown-button
journalctl -u shutdown-button
```

If you needed `--bus` in step 2, add it to the `ExecStart` line in the service file.

Hold the button for one second. The computer shuts down cleanly. The button cannot start it again.

## 4. Report the result

Please open an issue with what you saw, good or bad. Include the computer and its operating system version, the board maker, the assembler and any rotation they had to correct.
