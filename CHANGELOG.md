# Changelog

## Unreleased

- Receiver board, Rev D, with three screw-on antenna connectors, a parts list and a circuit simulation. Not built yet.
- A low-pass filter ahead of the aircraft amplifier, against phones and the board's own Bluetooth.
- An RF audit of every commit that simulates whether the radios disturb each other.
- Phones connect to the ESP32-C5, and the ESP32-S3's radio is off. Two radios at 2.4 GHz drowned each other out.
- An order package for PCBWay, attached to a GitHub release for every version tag.
- A case in two printed parts. Not printed yet.
- Firmware in C++ for both chips, with tests that run on a computer. Not run on hardware.
- A documented message format, a simulated receiver, and SDKs for React Native, Swift, Android and Python.
