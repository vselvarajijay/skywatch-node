# skywatch-node

[![checks](https://github.com/vselvarajijay/skywatch-node/actions/workflows/checks.yml/badge.svg)](https://github.com/vselvarajijay/skywatch-node/actions/workflows/checks.yml) [![license](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

An open receiver, 64 x 88 mm, for what is in the air nearby. It listens to aircraft positions, one airport voice channel at a time and drone Remote ID, and sends them to a phone over Bluetooth or to a computer over USB.

> **Not ready to build.** The board passes KiCad's design rules (DRC). It has not been manufactured, tested on hardware, or reviewed by an electrical engineer. The firmware compiles and its logic is tested on a computer, but it has never run on this board. This is not a certified device. Do not use it for navigation, for separating aircraft, or for anything else where safety depends on it.

![Top of the board with the copper tracks and vias highlighted in gold](docs/images/board-top.png)

The gold lines show the tracks under the black solder mask. Follow them on the [bottom](docs/images/board-bottom.png) or open the [four-layer copper map](docs/images/board-copper.svg) in a browser and click a pin to trace its connections.

See the [top view with solder mask](docs/rf-audit/after/mask-top.png) and the [layout review and checks](docs/rf-audit/results.md). The [housing views](hardware/README.md#case) show all three antenna ports on the top edge. The older print files have side ports and do not fit this revision.

![Skywatch enclosure with three top-edge antenna jacks](docs/images/case-front.jpg)

| It hears | On | With |
|---|---|---|
| Airliners and most other aircraft | 1090 MHz | ADSBee m1421 |
| Light aircraft in the US | 978 MHz | The same module |
| Pilots and controllers, one channel or a scan | 118-137 MHz AM | Si4732 behind a converter |
| Drones that send Remote ID | Bluetooth and Wi-Fi, 2.4 and 5 GHz | ESP32-C5 |

It only receives on aviation frequencies. Bluetooth to the phone is its one transmitter. It runs from USB-C, for example a power bank.

It cannot show aircraft and drones that transmit nothing, and it has no way to know that it missed one. An empty map is not an empty sky.

## What is here

| Folder | |
|---|---|
| [`hardware/`](hardware) | Schematic, board, [case design](hardware/README.md#case), [parts list](hardware/parts-list.csv) and the [questions for an RF engineer](hardware/rf-review.md) |
| [`firmware/`](firmware) | C++ programs for the board's two chips, their tests, and a simulated receiver |
| [`sdk/`](sdk) | Build your own app: [React Native](sdk/react-native), [Swift](sdk/swift), [Android](sdk/android), [Python](sdk/python) |
| [`docs/protocol.md`](docs/protocol.md) | The API: every message between the receiver and an app |
| `scripts/`, `tests/` | Generate, check and simulate the board |

## Try it without hardware

The simulated receiver runs the real firmware code on made-up aircraft, drones and sound. You need make, CMake, Ninja, a C++ compiler and [uv](https://docs.astral.sh/uv/).

```
make simulator
uv run --project sdk/python skywatch watch     # in a second terminal
```

## Check it

```
make check
```

This needs Docker and Node.js too. It checks the board with KiCad, proves that the checker catches mistakes, checks that the board fits its case, simulates the circuits with ngspice, and tests the firmware's logic and two of the SDKs. `make help` lists the rest. The same checks run on GitHub for every change, together with the firmware builds and the Swift and Android SDKs.

What the checks do not cover: anything that needs a real board, such as reception, range, heat, Bluetooth speed and power use.

## License

Everything here, hardware, software and documents, is under the [Apache License 2.0](LICENSE). Copyright 2026 the skywatch-node contributors.

The KiCad files contain symbols and footprints from the [KiCad libraries](https://www.kicad.org/libraries/license/), which are CC-BY-SA 4.0 with an exception that lets designs using them carry any license.
