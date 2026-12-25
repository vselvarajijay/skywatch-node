# Changelog

## Unreleased

### Sensor board Rev C

Not ready to order. It waits for a review by an RF engineer. Raspberry Pi 5 only.

- Added a receive-only tower radio, 118-137 MHz AM, with an SMA antenna connector and I2S audio.
- Two gain settings, so that handheld radios nearby do not overload it.
- The board is 65 x 56.5 mm with 4 layers. Rev B is unchanged.
- Added `tower_radio.py`, which tunes and records one channel, and `radio_budget.py`, which calculates the radio's performance.
- Every `make` command for a board takes `BOARD=rev-c`.

### Sensor board Rev B

Not manufactured. Jetson Orin Nano support is designed for, untested.

- The ADS-B and RADIO lights and the button now go through a TCA9536 I2C expander at 0x41. The board no longer uses any GPIO pins.
- Both lights stay off at power-up until software turns them on.
- Added a service that shuts the computer down when the button is held for one second. It replaces the `gpio-shutdown` overlay, which cannot work with Rev B.
- The board is black with white print, has square corners and carries the skywatch logo.
- The bring-up test works on both computers and finds the I2C bus itself.

### Repository

- Moved the sensor board from KiCad 7 to KiCad 9.0.9. No physical or electrical change: every pad, net, part position, hole, outline shape and track is the same as in Rev A.
- Added `make check`, `make export` and `make images`.
- Made the bring-up test testable without hardware.
- Added setup steps for readsb and RTLSDR-Airband.
- Added documentation, licenses and continuous integration.

## Sensor board Rev A

Tag `sensor-board-rev-a`. First design: BME280, three status lights and a shutdown button for the Raspberry Pi header. Not manufactured.
