# skywatch-node

An open receiver node for small airports: a Raspberry Pi 5 that listens to aircraft position broadcasts and tower radio, with a small custom board for a temperature, humidity and pressure sensor, status lights and a shutdown button.

[![checks](../../actions/workflows/checks.yml/badge.svg)](../../actions/workflows/checks.yml)
[![licenses](https://img.shields.io/badge/licenses-CERN--OHL--P--2.0%20%7C%20Apache--2.0%20%7C%20CC--BY--4.0-blue)](#licenses)

> **Status: untested design.** The sensor board has passed KiCad's design rule check. It has not been manufactured, tested on hardware, or reviewed by an electrical engineer. Build it at your own risk.
>
> This project is not certified. Do not use it for navigation, for separating aircraft, or for anything else where safety depends on it.

![Top of the sensor board](docs/images/board-top.png)

*Rendered from the KiCad files. SW1 shows only its pads because KiCad has no 3D model for it.*

```mermaid
flowchart LR
    A1[1090 MHz antenna] --> S1[RTL-SDR receiver 1]
    A2[118-137 MHz antenna] --> S2[RTL-SDR receiver 2]
    S1 -- USB --> R
    S2 -- USB --> T
    subgraph PI[Raspberry Pi 5]
        R[readsb]
        T[RTLSDR-Airband]
        O[Raspberry Pi OS]
    end
    subgraph B[Sensor board, on the 40-pin header]
        U1[BME280 sensor]
        SW1[Shutdown button]
        D[RADIO and ADS-B lights]
        P[PWR light]
    end
    R --> M[Aircraft map and data]
    T --> F[Audio recordings]
    U1 -- I2C --> O
    SW1 -- GPIO17 --> O
    O -- GPIO27, GPIO22 --> D
    O -- 3.3 V --> P
```

## What it does and does not do

It does:

- receive ADS-B, the position broadcasts aircraft send on 1090 MHz
- receive tower radio, 118-137 MHz AM
- measure temperature, humidity and pressure inside the enclosure
- shut the Pi down cleanly from a button

It does not:

- transmit anything, on any frequency
- see aircraft that do not broadcast ADS-B
- give weather observations fit for aviation use
- drive the ADS-B and RADIO lights during normal operation yet. Today only the bring-up test uses them.

Rules on receiving and recording air traffic radio differ by country. Check yours first.

## Hardware

You need a Raspberry Pi 5, its power supply, two RTL-SDR USB receivers, an antenna for each band, and optionally the sensor board. The receivers work without it.

The board is 65 x 22 mm with 2 layers. It plugs onto the 40-pin header from above and lines up with the Pi's two mounting holes on that edge. It supports Raspberry Pi only. NVIDIA Jetson developer kits pass most header signals through weak level shifters, so the lights and button would be unreliable there.

[![Schematic](docs/images/schematic.svg)](docs/images/schematic.pdf)

[Schematic as PDF](docs/images/schematic.pdf). Design files are in [hardware/sensor-board](hardware/sensor-board).

### Header pins

| Header pin | Raspberry Pi signal | Used for |
|---|---|---|
| 1, 17 | 3.3 V | Power for the board and the PWR light |
| 3 | GPIO2, SDA | BME280 data, I2C address 0x76 |
| 5 | GPIO3, SCL | BME280 clock |
| 11 | GPIO17 | Shutdown button, low when pressed |
| 13 | GPIO27 | RADIO light, on when high |
| 15 | GPIO22 | ADS-B light, on when high |
| 6, 9, 14, 20, 25, 30, 34, 39 | Ground | Ground |
| 2, 4 | 5 V | Not used |

All other pins are left unconnected. The I2C pull-up resistors are on the Pi.

### Parts

| Reference | Part | Manufacturer number | LCSC |
|---|---|---|---|
| U1 | Bosch BME280 sensor | BME280 | C92489 |
| J1 | 2x20 socket, 2.54 mm, on the bottom | PM254-2-20-Z-8.5 | C2897421 |
| SW1 | Push button | TS-1187A-B-A-B | C318884 |
| D1, D2, D3 | Red LED, 0603 | KT-0603R | C2286 |
| C1, C2, C3 | 100 nF capacitor, 0603 | CC0603KRX7R9BB104 | C14663 |
| R1, R2, R3, R5 | 1 kΩ resistor, 0603 | 0603WAF1001T5E | C21190 |
| R4 | 10 kΩ resistor, 0603 | 0603WAF1002T5E | C25804 |

[parts.json](hardware/sensor-board/parts.json) is the source for this list and for every connection.

## Software quick start

On a Raspberry Pi 5 with Raspberry Pi OS:

1. Give each receiver its own serial number, then install `readsb` and `RTLSDR-Airband`. [software/README.md](software/README.md) has the commands.
2. Set your location and your tower frequency.
3. Open `http://<address of the Pi>/tar1090` to see aircraft.

With a sensor board fitted, also run the bring-up test in [docs/bring-up.md](docs/bring-up.md).

## Build your own board

No one has built this board yet. Order a small batch and follow the checks in order.

1. **Export.** Install Docker, make and [uv](https://docs.astral.sh/uv/), then run `make check` and `make export`. The files appear in `build/sensor-board-rev-a/`. Releases carry the same package.
2. **Order.** Upload `gerbers.zip`, `bom.csv` and `placement.csv`. Board settings are in [docs/ordering.md](docs/ordering.md).
3. **Check the placement preview.** Confirm the sensor's pin 1, the direction of the lights and the side of the socket before you pay. [docs/ordering.md](docs/ordering.md) says what to look for.
4. **Solder J1**, if the assembler did not. The socket goes on the bottom and is soldered from the top. See [docs/assembly.md](docs/assembly.md).
5. **Check with a multimeter** before the board touches a Pi. See [docs/assembly.md](docs/assembly.md).
6. **First power-on.** Follow [docs/bring-up.md](docs/bring-up.md).

## Validation

`make check` runs in KiCad 9.0.9 from a pinned container image. It proves that:

- the schematic passes KiCad's electrical rules check, with one [documented exception](hardware/sensor-board/README.md#accepted-rule-finding)
- the board passes KiCad's design rules check and agrees with the schematic
- every pin has the same net in `parts.json`, the schematic and the board
- J1 pins 1, 2, 39 and 40 are where Raspberry Pi's mechanical drawing puts them, with the socket on the bottom
- every part has a manufacturer number and an LCSC number, and the BOM, placement file and board list the same parts
- the KiCad files are what the generator writes from `parts.json` and `scripts/layout.py`
- the Python code passes its tests and linting
- the checker fails when nets are swapped or the header moves

It cannot prove that:

- the circuit works, or that the design is good. KiCad checks rules, not intent.
- the part numbers are in stock, or that the assembler mounts the parts the right way round
- the board fits around a particular case or cooler
- the sensor reads the air temperature rather than the Pi's heat. The slot beside U1 should help, but no one has measured how much.
- anything works on real hardware

## Repository layout

```
hardware/sensor-board/   KiCad project, parts.json, builder notes
scripts/                 generate, check and export the board
software/                bring-up test and receiver configuration
tests/                   tests that run without hardware
docs/                    architecture, assembly, bring-up, ordering, images
```

[docs/architecture.md](docs/architecture.md) explains how the pieces fit together. `make help` lists the commands.

## Roadmap

- Build and test Rev A on a Raspberry Pi 5.
- Rev B: one board for Raspberry Pi 5 and Jetson Orin Nano, with the lights and button behind an I2C expander.
- Drive the ADS-B and RADIO lights from the state of the receivers.
- Publish the sensor's readings.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). A review by an electrical engineer, or a report from a built board, would help most.

## Licenses

| What | License |
|---|---|
| `hardware/`, `docs/images/` | [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt) |
| `scripts/`, `software/`, `tests/`, `.github/` and the build files | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `docs/` except images, `software/README.md` | [CC-BY-4.0](LICENSES/CC-BY-4.0.txt) |

[LICENSE](LICENSE) has the details.
