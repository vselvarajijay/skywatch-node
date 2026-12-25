# skywatch-node

An open receiver node for small airports: a Raspberry Pi 5 that listens to aircraft position broadcasts and tower radio, with a small custom board that carries a temperature, humidity and pressure sensor, status lights and a shutdown button.

[![checks](../../actions/workflows/checks.yml/badge.svg)](../../actions/workflows/checks.yml)
[![licenses](https://img.shields.io/badge/licenses-CERN--OHL--P--2.0%20%7C%20Apache--2.0%20%7C%20CC--BY--4.0-blue)](#licenses)

> **Status: untested design.** The sensor board has passed KiCad's design rule check. It has not been manufactured, tested on hardware, or reviewed by an electrical engineer. Build it at your own risk.
>
> This project is not certified. Do not use it for navigation, for separating aircraft, or for anything else where safety depends on it.

![Top of the sensor board](docs/images/board-top.png)

*Sensor board Rev B, rendered from the KiCad files. SW1 shows only its pads because KiCad has no 3D model for it.*

There are two boards. This page describes **Rev B** unless it says otherwise. [Rev C](hardware/sensor-board-rev-c) adds a tower radio on the board, so the second USB receiver is not needed. **Rev C will not be ordered as it is.** A [USB radio board](hardware/radio-board) for the Jetson Orin Nano Developer Kit replaces it for the RF review. **Do not order that one either until the [review](hardware/radio-board/rf-review.md) is done.**

```mermaid
flowchart LR
    A1[1090 MHz antenna] --> S1[RTL-SDR receiver 1]
    A2[118-137 MHz antenna] --> S2[RTL-SDR receiver 2]
    S1 -- USB --> R
    S2 -- USB --> T
    subgraph PI[Raspberry Pi 5]
        R[readsb]
        T[RTLSDR-Airband]
        O[Operating system]
        V[Shutdown service]
    end
    subgraph B[Sensor board, on the 40-pin header]
        U1[BME280 sensor]
        U2[I2C expander]
        SW1[Shutdown button]
        D[RADIO and ADS-B lights]
        P[PWR light]
    end
    R --> M[Aircraft map and data]
    T --> F[Audio recordings]
    U1 -- I2C --> O
    U2 <-- I2C --> O
    SW1 --> U2
    U2 --> D
    O --> V
    V -- shuts down --> O
    P --- X[3.3 V from the header]
```

## What it does and does not do

It does:

- receive ADS-B, the position broadcasts aircraft send on 1090 MHz
- receive tower radio, 118-137 MHz AM
- measure temperature, humidity and pressure inside the enclosure
- shut the computer down cleanly from a button

It does not:

- transmit anything, on any frequency
- see aircraft that do not broadcast ADS-B
- give weather observations fit for aviation use
- drive the ADS-B and RADIO lights during normal operation yet. Today only the bring-up test uses them.

Rules on receiving and recording air traffic radio differ by country. Check yours first.

## Hardware

You need a Raspberry Pi 5 with its power supply, two RTL-SDR USB receivers, an antenna for each band, and optionally the sensor board. The receivers work without it.

The board is 65 x 22 mm with 2 layers and plugs onto the 40-pin header from above. Only 3.3 V, ground and one I2C bus reach the header.

| Host | Support | I2C bus on pins 3 and 5 | Fit |
|---|---|---|---|
| Raspberry Pi 5 | Main target, untested | 1 | Sits over the Pi and lines up with its two mounting holes on that edge |
| Jetson Orin Nano Developer Kit | **Designed for, untested** | 7 | Sticks out past the edge of the carrier board, held only by the socket |

The lights and button use an I2C expander because Jetson developer kits pass most header signals through weak level shifters. The I2C pins do not go through them.

[![Schematic](docs/images/schematic.svg)](docs/images/schematic.pdf)

[Schematic as PDF](docs/images/schematic.pdf). Design files are in [hardware/sensor-board](hardware/sensor-board).

### Header pins

| Header pin | Signal | Used for |
|---|---|---|
| 1, 17 | 3.3 V | Power for the board and the PWR light |
| 3 | I2C data, SDA | Sensor at 0x76, expander at 0x41 |
| 5 | I2C clock, SCL | Sensor and expander |
| 6, 9, 14, 20, 25, 30, 34, 39 | Ground | Ground |
| 2, 4 | 5 V | Not used |

All other pins are left unconnected. The I2C pull-up resistors are on the host.

| Expander pin | Used for |
|---|---|
| P0 | Shutdown button, low when pressed |
| P1 | ADS-B light, on when low |
| P2 | RADIO light, on when low |
| P3 | Not used |

At power-up the expander's pins are inputs, so both lights stay off until software turns them on.

### Parts

| Reference | Part | Manufacturer number | LCSC |
|---|---|---|---|
| U1 | Bosch BME280 sensor | BME280 | C92489 |
| U2 | Texas Instruments TCA9536 I2C expander | TCA9536DGKR | C3194610 |
| J1 | 2x20 socket, 2.54 mm, on the bottom | PM254-2-20-Z-8.5 | C2897421 |
| SW1 | Push button | TS-1187A-B-A-B | C318884 |
| D1, D2, D3 | Red LED, 0603 | KT-0603R | C2286 |
| C1, C2, C3, C4 | 100 nF capacitor, 0603 | CC0603KRX7R9BB104 | C14663 |
| R1, R2, R3, R5 | 1 kΩ resistor, 0603 | 0603WAF1001T5E | C21190 |
| R4 | 10 kΩ resistor, 0603 | 0603WAF1002T5E | C25804 |

[parts.json](hardware/sensor-board/parts.json) is the source for this list and for every connection.

## Rev C, with the tower radio on the board

[![Top of sensor board Rev C](docs/images/rev-c-board-top.png)](hardware/sensor-board-rev-c)

Rev C keeps everything on Rev B and adds a receive-only 118-137 MHz AM receiver, with a screw-on SMA antenna connector and digital audio to the Pi. It is 65 x 56.5 mm with 4 layers and fits the Raspberry Pi 5 only.

The calculated sensitivity is 0.6 µV with typical parts, for 10 dB signal-to-noise. No one has measured it. Aircraft positions still need the 1090 MHz USB receiver.

[Its README](hardware/sensor-board-rev-c/README.md) covers the design, and [docs/tower-radio.md](docs/tower-radio.md) covers recording a channel.

## The goal: one small unit

[![The carrier unit](docs/images/carrier-front.jpg)](hardware/carrier)

One box, about 117 x 95 x 63 mm, with the Jetson module, SSD, Power over Ethernet and both radios. Our own carrier board replaces NVIDIA's developer kit board, and a radio board plugs in underneath.

**This is a size and layout proposal.** The carrier has no schematic or board layout yet. See [its README](hardware/carrier/README.md).

## USB radio board

[![Top of the USB radio board](docs/images/radio-board-top.png)](hardware/radio-board)

A test board for a planned [airspace dev kit](hardware/airspace-dev-kit/README.md). One USB-C cable to a stock Jetson dev kit carries tower audio, ADS-B and a jack for the user's own handheld radio. It receives only. The jack closes an isolated contact on the user's radio, and a person must start every transmission.

It is a design with firmware that compiles. Nothing has been built or tested. See [its README](hardware/radio-board/README.md) and the [test plan](docs/radio-board-test-plan.md).

## Software quick start

On a Raspberry Pi 5 with Raspberry Pi OS:

1. Give each receiver its own serial number, then install `readsb` and `RTLSDR-Airband`. [software/README.md](software/README.md) has the commands.
2. Set your location and your tower frequency.
3. Open `http://<address of the Pi>/tar1090` to see aircraft.

With a sensor board fitted, also run the bring-up test and install the shutdown service. Both are in [docs/bring-up.md](docs/bring-up.md).

The receiver setup is written for Raspberry Pi OS. It has not been worked out for the Jetson.

## Build your own board

No one has built this board yet. Order a small batch and follow the checks in order.

1. **Export.** Install Docker, make and [uv](https://docs.astral.sh/uv/), then run `make check` and `make export`. The files appear in `build/sensor-board-rev-b/`. Releases carry the same package.
2. **Order.** Upload `gerbers.zip`, `bom.csv` and `placement.csv`. Board settings are in [docs/ordering.md](docs/ordering.md).
3. **Check the placement preview.** Confirm the sensor's pin 1, the direction of the lights and the side of the socket before you pay. [docs/ordering.md](docs/ordering.md) says what to look for.
4. **Solder J1**, if the assembler did not. The socket goes on the bottom and is soldered from the top. See [docs/assembly.md](docs/assembly.md).
5. **Check with a multimeter** before the board touches a computer. See [docs/assembly.md](docs/assembly.md).
6. **First power-on.** Follow [docs/bring-up.md](docs/bring-up.md).

## Validation

`make check` checks all three boards in KiCad 9.0.9 from a pinned container image. It proves that:

- the schematic passes KiCad's electrical rules check, with one [documented exception](hardware/sensor-board/README.md#accepted-rule-finding)
- the board passes KiCad's design rules check and agrees with the schematic
- every pin has the same net in `parts.json`, the schematic and the board
- J1 pins 1, 2, 39 and 40 are where Raspberry Pi's mechanical drawing puts them, with the socket on the bottom
- every part has a manufacturer number and an LCSC number or another named seller, and the BOM, placement file and board list the same parts
- the KiCad files are what the generator writes from `parts.json` and the layout script
- on Rev C, the antenna track calculates to 50 Ω, only the radio's own signals and supplies enter the shield, and the calculated sensitivity stays under 1 µV with the IF amplifier
- on the USB radio board, only two transformers and a relay cross the isolation gap, and the push-to-talk circuit is wired as described
- the push-to-talk rules and clock settings in the firmware pass their tests on a normal computer. `make firmware` compiles the rest.
- the Python code passes its tests and linting
- the checker fails when nets are swapped or the header moves

It cannot prove that:

- the circuit works, or that the design is good. KiCad checks rules, not intent.
- the part numbers are in stock, or that the assembler mounts the parts the right way round
- the board fits around a particular case or cooler, or stays seated on a Jetson
- the sensor reads the air temperature rather than the computer's heat. The slot beside U1 should help, but no one has measured how much.
- the Rev C radio's budget is right. It is a calculation from datasheets.
- anything works on real hardware

## Repository layout

```
hardware/sensor-board/         Rev B: KiCad project, parts.json, builder notes
hardware/sensor-board-rev-c/   Rev C, not ready to order: the same, and the RF review pack
hardware/pocket/               pocket receiver for iPhone, do not order: board design, case concept
hardware/radio-board/          USB radio board, do not order: the same, with an RF review pack and costs
hardware/carrier/              the single unit: layout proposal and printable case
hardware/airspace-dev-kit/     feasibility report for the Jetson carrier
firmware/radio-board/          firmware for the USB radio board
scripts/                       generate, check and export the boards
software/                      bring-up test, shutdown service, tower radio, receiver configuration
tests/                         tests that run without hardware
docs/                          architecture, assembly, bring-up, ordering, tower radio, images
```

[docs/architecture.md](docs/architecture.md) explains how the pieces fit together. `make help` lists the commands.

## Roadmap

- Build Rev B and test it on a Raspberry Pi 5.
- Have an RF engineer review the USB radio board, then build five and run the test plan.
- Test Rev B on a Jetson Orin Nano. Until then, Jetson support stays "designed for, untested".
- Drive the ADS-B and RADIO lights from the state of the receivers.
- Publish the sensor's readings.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). A review by an electrical engineer, or a report from a built board, would help most.

## Licenses

| What | License |
|---|---|
| `hardware/`, `docs/images/` | [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt) |
| `scripts/`, `software/`, `firmware/`, `tests/`, `.github/` and the build files | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `docs/` except images, `software/README.md` | [CC-BY-4.0](LICENSES/CC-BY-4.0.txt) |

[LICENSE](LICENSE) has the details.
