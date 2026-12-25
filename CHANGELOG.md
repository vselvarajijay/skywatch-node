# Changelog

## Unreleased

- The repository now holds one product, the Skywatch receiver. The Raspberry Pi and Jetson designs are in the git history under the tag `pi-and-jetson-boards`.
- Board Rev B: amplifier before the aircraft splitter, power from USB-C only, no battery. Rev A was not built.
- A case in two printed parts. Not printed yet.
- Firmware in C++ for both chips, with host tests. Not run on hardware.
- A documented message format, a simulated receiver, and SDKs for React Native, Swift, Android and Python.
- Circuit simulation with ngspice as part of the checks. It showed slightly more filter loss than the earlier calculation, which was corrected.
