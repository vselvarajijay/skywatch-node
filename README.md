# Skywatch Node

Skywatch Node is an open-source USB-C receiver for **aircraft position broadcasts, airband voice and drone Remote ID**.

**Rev D is the current board and the one to review. It has not been built or measured. Do not order it.**

## How to review

1. **Look at the board** on the [review page](https://vselvarajijay.github.io/skywatch-node/), in the [schematic PDF](docs/images/schematic.pdf) or in the [KiCad project](hardware/skywatch_receiver.kicad_pro).
2. **Pick a question** from the [review brief](hardware/rf-review.md). The most important come first, and each says whether the files can answer it or only a bench test can.
3. **Tell us what you found.** [Open a design review issue](https://github.com/vselvarajijay/skywatch-node/issues/new?template=design-review.yml), or send a [pull request](https://github.com/vselvarajijay/skywatch-node/pulls). One concern is enough. You don't need RF experience or hardware to [contribute](CONTRIBUTING.md).

Everything here is open source: the hardware under [CERN-OHL-P-2.0](hardware/LICENSE), the firmware, software and documents under [Apache-2.0](LICENSE). [LICENSING.md](LICENSING.md) says which file is which. Contributors, including reviewers, are credited in [CONTRIBUTORS.md](CONTRIBUTORS.md).

[![Checks](https://github.com/vselvarajijay/skywatch-node/actions/workflows/checks.yml/badge.svg)](https://github.com/vselvarajijay/skywatch-node/actions/workflows/checks.yml) [![Hardware license](https://img.shields.io/badge/hardware-CERN--OHL--P--2.0-blue)](hardware/LICENSE) [![Software and documents license](https://img.shields.io/badge/software_and_docs-Apache--2.0-blue)](LICENSE)

[![Skywatch Rev D from above, with three SMA jacks on the left, USB-C at the top and four green status LEDs lit on the right](docs/images/board-assembled.jpg)](docs/images/board-assembled.jpg)

*Rev D · 64 × 88 mm · Four layers · 164 fitted components · [Full-resolution render](docs/images/board-assembled.jpg)*

[Try the simulator](#try-it-without-hardware) · [Explore the PCB](#explore-the-pcb) · [View the enclosure](#enclosure) · [Read the layout report](docs/rf-audit/results.md)

## Three antenna inputs

The three SMA jacks on the left edge of the render are spaced 20 mm apart.

| Position | Board label | What it receives | Receiver |
|---|---|---|---|
| Top · J2 | AIRBAND | 118–137 MHz AM voice, one channel at a time or a scan | Si4732 with a frequency converter |
| Center · J4 | REMOTE ID | Drone Remote ID over Bluetooth and 2.4/5 GHz Wi-Fi | ESP32-C5 |
| Bottom · J3 | ADS-B/UAT | Aircraft broadcasts on 1090 MHz and US UAT on 978 MHz | ADSBee m1421 |

### Why two ESP32 modules?

- **ESP32-S3 (U40, lower right)** runs the receiver, controls airband tuning and sends data and audio to a computer over USB, or to phones through the C5. Its own radio stays off.
- **ESP32-C5 (U41, lower left)** scans Wi-Fi and Bluetooth for drone Remote ID and holds the Bluetooth LE link to phones. One radio does both, because a second one at 2.4 GHz would drown it out. Its antenna path needs a separate 5 cm, 50 Ω U.FL jumper from J5 to the module. The [enclosure view](docs/images/case-board.jpg) illustrates the connection.

Skywatch only receives on aviation frequencies. Aircraft and drones can go undetected, even when they broadcast. The design is uncertified. **Never use it for navigation, aircraft separation or other safety-critical decisions.**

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

The KiCad views below put the antenna jacks along the top. The [populated render](docs/images/board-assembled.jpg) adds 12 missing component models based on package drawings and leaves the RF shield cover off to show the circuitry. Solder joints, markings and LED brightness are illustrative.

| Front with solder mask | Front with tracks highlighted |
|:---:|:---:|
| [![Rev D front showing the port labels, component layout and silkscreen](docs/rf-audit/after/mask-top.png)](docs/rf-audit/after/mask-top.png) | [![The same board with routed tracks and vias highlighted in gold](docs/images/board-top.png)](docs/images/board-top.png) |

The gold overlay reveals tracks beneath the black solder mask. A ring marks a via to another layer. Download the [interactive four-layer copper map](docs/images/board-copper.svg) and open it in a browser. Click any pad, track or via to highlight its entire net.

[Rear silkscreen](docs/rf-audit/after/mask-bottom.png) · [Rear tracks](docs/images/board-bottom.png) · [Schematic PDF](docs/images/schematic.pdf) · [KiCad board](hardware/skywatch_receiver.kicad_pcb) · [Net list before FL4](docs/rf-audit/final-nets.md)

### Rev D verification

| Check | Result |
|---|---|
| KiCad 9.0.9 | [Zero ERC violations](docs/rf-audit/after/erc.json), [zero DRC violations, unconnected items or schematic mismatches](docs/rf-audit/after/drc.json) |
| Circuit preservation, before FL4 | The [original](docs/rf-audit/baseline/pin-nets.csv) and [revised](docs/rf-audit/after/pin-nets.csv) layouts have identical assignments for all 527 pins |
| Antenna feeds | All three use the front layer over the inner ground plane, with no signal vias |
| Radios together | **Not proven.** In simulation, no transmitter on the board drowns out a receiver any more. Unknown noise levels, and how many drone messages the ESP32-C5 misses while it serves phones, need measurements. See the [RF audit](audit/REPORT.md) |
| USB data | Both lines pass through the ESD protector on the front layer. Calculated length mismatch is below 0.001 mm in either plug orientation |

The masked images, KiCad reports, net list and pin assignments linked above were saved before low-pass filter FL4 was added on December 28, 2026. The current board has 107 nets and 531 pins, and passes the same checks. The [layout report](docs/rf-audit/results.md) compares every copper layer and explains the tradeoffs, including longer outer antenna feeds. The 50 Ω RF and 90 Ω differential USB targets depend on the final stackup. Reception, range, heat, power draw and Bluetooth throughput need physical testing.

## Enclosure

<p align="center">
  <a href="docs/images/case-front.jpg"><img src="docs/images/case-front.jpg" width="48%" alt="Closed Skywatch enclosure with three top-mounted SMA jacks"></a>
  <a href="docs/images/case-open.jpg"><img src="docs/images/case-open.jpg" width="48%" alt="Exploded CAD view showing the lid, receiver board and vented base"></a>
</p>

The enclosure measures 71.6 × 101.8 × 16.1 mm excluding connectors. These CAD views show the three openings along one edge. **Do not print the saved STEP, STL or 3MF files.** They still use the earlier layout, and their openings block both outer antenna jacks.

[See the antenna openings](docs/images/case-antennas.jpg) · [See the board in the base](docs/images/case-board.jpg) · [Check fit and dimensions](hardware/README.md#case)

## What is here

| Path | Contents |
|---|---|
| [Hardware](hardware/README.md) | KiCad sources, [parts list](hardware/parts-list.csv), antenna connections and enclosure design |
| [Firmware](firmware/README.md) | ESP32-S3 and ESP32-C5 programs, shared C++ logic, host tests and simulator |
| [SDKs](sdk/) | [Python](sdk/python/), [React Native](sdk/react-native/), [Swift](sdk/swift/) and [Android](sdk/android/) clients |
| [Rev D studies](docs/rev-d/README.md) | Calculations, simulations and test plans behind the review questions |
| [RF audit](audit/REPORT.md) | Whether the radios can run together, checked on every commit |
| [Protocol](docs/protocol.md) | Commands, message formats and [test vectors](sdk/test-vectors.json) |
| [Scripts](scripts/) and [tests](tests/) | Board generation, CAD rendering, circuit simulations and regression checks |

### Background

- [Board revisions](https://vselvarajijay.github.io/skywatch-node/revisions.html) lists what changed in each one.
- The [six-layer study](docs/six-layer-study/README.md) is a layout experiment on an older Rev D. It is not a current board.

## Check it

With the simulator prerequisites, Docker and Node.js 24 installed, run the project checks from the repository root.

```sh
make check
```

This runs KiCad, the enclosure fit check, ngspice simulations, firmware host tests and the Python and React Native SDK tests. [GitHub Actions](https://github.com/vselvarajijay/skywatch-node/actions/workflows/checks.yml) also builds both firmware images and checks Swift and Android.

Use `make case-images` with Blender to refresh the enclosure views without rewriting print files. Run `make help` for other targets or see the [contributing guide](CONTRIBUTING.md).

## License

| Part | License |
|---|---|
| Hardware: `hardware/`, and the board files and images in `docs/` | [CERN-OHL-P-2.0](hardware/LICENSE) |
| Everything else: firmware, SDKs, scripts, tests, audit and written documents | [Apache-2.0](LICENSE) |

[LICENSING.md](LICENSING.md) lists the exact files, and the material from others. Copyright 2026 the skywatch-node [contributors](CONTRIBUTORS.md).

The KiCad files contain symbols and footprints from the [KiCad libraries](https://www.kicad.org/libraries/license/), which are CC-BY-SA 4.0 with an exception that lets designs using them carry any license. Two footprints in `hardware/skywatch.pretty` are changed copies from there and stay CC-BY-SA 4.0.
