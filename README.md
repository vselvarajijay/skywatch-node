# Skywatch Node

[![Checks](https://github.com/vselvarajijay/skywatch-node/actions/workflows/checks.yml/badge.svg)](https://github.com/vselvarajijay/skywatch-node/actions/workflows/checks.yml) [![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

Skywatch Node is an open-source receiver for **aircraft position broadcasts, airband voice and drone Remote ID**. The design fits on a 64 × 88 mm board powered by USB-C. Apps can use the same [message protocol](docs/protocol.md) over Bluetooth LE on a phone or USB serial on a computer.

[Try the simulator](#try-it-without-hardware) · [Explore the PCB](#explore-the-pcb) · [View the enclosure](hardware/README.md#case) · [Read the layout report](docs/rf-audit/results.md)

<p align="center">
  <a href="docs/images/case-front.jpg"><img src="docs/images/case-front.jpg" width="48%" alt="Closed Skywatch enclosure with three top-mounted SMA jacks"></a>
  <a href="docs/images/case-open.jpg"><img src="docs/images/case-open.jpg" width="48%" alt="Exploded CAD view showing the lid, receiver board and vented base"></a>
</p>

> [!WARNING]
> **Rev D is a design under review.** The images are CAD renders. The board has not been manufactured or tested. Both firmware images compile, and the shared logic has been tested on a computer. **Do not order the board or print the saved STEP, STL or 3MF files.** Those files still have side openings that block the two outer antenna jacks.

## Three antenna inputs

With the component side facing you and the SMA jacks along the top, the ports are spaced 20 mm apart. [See the board seated in the base](docs/images/case-board.jpg).

| Position | Board label | What it receives | Receiver |
|---|---|---|---|
| Left · J3 | ADS-B/UAT | Aircraft broadcasts on 1090 MHz and US UAT on 978 MHz | ADSBee m1421 |
| Center · J4 | REMOTE ID | Drone Remote ID over Bluetooth and 2.4/5 GHz Wi-Fi | ESP32-C5 |
| Right · J2 | AIRBAND | 118–137 MHz AM voice, one channel at a time or a scan | Si4732 with a frequency converter |

The center port connects to J5. A separate **5 cm, 50 Ω U.FL jumper** completes the path to the ESP32-C5. The ESP32-S3 uses its own antenna for the Bluetooth connection to a phone.

Skywatch only receives on aviation frequencies. It can miss broadcasts and cannot detect aircraft or drones that transmit nothing. The design is uncertified. **Never use it for navigation, aircraft separation or other safety-critical decisions.**

## Try it without hardware

The simulator runs the shared firmware logic with synthetic aircraft near San Francisco, two drones and a tone in place of voice. Install Make, CMake, Ninja, a C++20 compiler and [uv](https://docs.astral.sh/uv/). Run both commands from the repository root.

**Terminal 1** starts the receiver on `127.0.0.1:7373`. Leave it running.

```sh
make simulator
```

**Terminal 2** connects the Python client.

```sh
uv run --project sdk/python skywatch watch
```

You should see one JSON message per line, including `Drone` and `Status` events. See the [simulator guide](firmware/README.md#simulated-receiver) to change the location or connect an app over WebSocket.

## Explore the PCB

| Front with solder mask | Front with tracks highlighted |
|:---:|:---:|
| [![Rev D front showing the port labels, component layout and silkscreen](docs/rf-audit/after/mask-top.png)](docs/rf-audit/after/mask-top.png) | [![The same board with routed tracks and vias highlighted in gold](docs/images/board-top.png)](docs/images/board-top.png) |

The gold overlay reveals tracks beneath the black solder mask. A ring marks a via to another layer. Download the [interactive four-layer copper map](docs/images/board-copper.svg) and open it in a browser. Click any pad, track or via to highlight its entire net. Some modules appear as bare pads because their 3D models are missing.

[Rear silkscreen](docs/rf-audit/after/mask-bottom.png) · [Rear tracks](docs/images/board-bottom.png) · [Schematic PDF](docs/images/schematic.pdf) · [KiCad board](hardware/skywatch_receiver.kicad_pcb) · [All 106 nets](docs/rf-audit/final-nets.md)

### Rev D verification

| Check | Result |
|---|---|
| KiCad 9.0.9 | [Zero ERC violations](docs/rf-audit/after/erc.json), [zero DRC violations, unconnected items or schematic mismatches](docs/rf-audit/after/drc.json) |
| Circuit preservation | The [original](docs/rf-audit/baseline/pin-nets.csv) and [revised](docs/rf-audit/after/pin-nets.csv) layouts have identical assignments for all 527 pins |
| Antenna feeds | All three use the front layer over the inner ground plane, with no signal vias |
| USB data | Both lines pass through the ESD protector on the front layer. Calculated length mismatch is below 0.001 mm in either plug orientation |

The [layout report](docs/rf-audit/results.md) compares every copper layer and explains the tradeoffs, including longer outer antenna feeds. The 50 Ω RF and 90 Ω differential USB targets depend on the final stackup. An [RF engineer still needs to review the design](hardware/rf-review.md). Reception, range, heat, power draw and Bluetooth throughput need physical testing.

## What is here

| Path | Contents |
|---|---|
| [Hardware](hardware/README.md) | KiCad sources, [parts list](hardware/parts-list.csv), antenna connections and enclosure design |
| [Firmware](firmware/README.md) | ESP32-S3 and ESP32-C5 programs, shared C++ logic, host tests and simulator |
| [SDKs](sdk/) | [Python](sdk/python/), [React Native](sdk/react-native/), [Swift](sdk/swift/) and [Android](sdk/android/) clients |
| [Protocol](docs/protocol.md) | Commands, message formats and [test vectors](sdk/test-vectors.json) |
| [Scripts](scripts/) and [tests](tests/) | Board generation, CAD rendering, circuit simulations and regression checks |

## Check it

With the simulator prerequisites, Docker and Node.js 24 installed, run the project checks from the repository root.

```sh
make check
```

This runs KiCad, the enclosure fit check, ngspice simulations, firmware host tests and the Python and React Native SDK tests. [GitHub Actions](https://github.com/vselvarajijay/skywatch-node/actions/workflows/checks.yml) also builds both firmware images and checks Swift and Android.

Use `make case-images` with Blender to refresh the [four enclosure views](hardware/README.md#case) without rewriting print files. Run `make help` for other targets or see the [contributing guide](CONTRIBUTING.md).

## License

The hardware, software and documentation are available under the [Apache License 2.0](LICENSE). Copyright 2026 the skywatch-node contributors.

The KiCad files contain symbols and footprints from the [KiCad libraries](https://www.kicad.org/libraries/license/), which are CC-BY-SA 4.0 with an exception that lets designs using them carry any license.
