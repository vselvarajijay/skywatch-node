# Changelog

## Unreleased

- Moved the sensor board from KiCad 7 to KiCad 9.0.9. No physical or electrical change: every pad, net, part position, hole, outline shape and track is the same as in Rev A.
- Added `make check`, `make export` and `make images`.
- Split the bring-up test into logic and hardware access, and added tests.
- Added setup steps for readsb and RTLSDR-Airband.
- Added documentation, licenses and continuous integration.

## Sensor board Rev A

Tag `sensor-board-rev-a`. First design: BME280, three status lights and a shutdown button for the Raspberry Pi header. Not manufactured.
