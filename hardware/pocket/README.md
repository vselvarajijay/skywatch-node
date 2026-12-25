# Pocket receiver

> **Do not order yet.** The circuit board passes KiCad's electrical and design rules (DRC). It has not been manufactured, tested on hardware, or reviewed by an electrical engineer, and the [RF review](rf-review.md) comes first. The case is a concept. It is not certified. Do not use it for navigation, for separating aircraft, or for anything else where safety depends on it.

A magnetic battery pack for the back of an iPhone, with its own receivers. It is meant to pick up aircraft positions, one airport voice channel at a time, and drone Remote ID, and to send them to an app. It charges the phone while it does so. It has no transmitter on aviation frequencies. Bluetooth and the charging coil do transmit.

![The receiver on the back of a phone](../../docs/images/pocket-phone.jpg)

![Standing on a table](../../docs/images/pocket-stand.jpg)

![Taken apart](../../docs/images/pocket-open.jpg)

*Rendered by script. The phone is a plain block at Apple's published outside size. The parts inside are placeholder blocks.*

| | |
|---|---|
| Size | Concept: 71 x 98 x 19.4 mm without antennas. The real board needs a deeper case or lower plugs, see below. |
| Battery | Room for a 62 x 80 x 6.3 mm cell, swelling allowance included. The aim is 5,000 mAh; no cell has been chosen. |
| Phone | Drawn for the iPhone 18 Pro. The magnet position and the lower edge of the camera area are assumptions, to be checked against Apple's drawings. |
| Stand | A folding frame. The phone leans back 30 degrees on its own bottom edge and the frame. |
| Case | Plastic, so that Bluetooth and charging get through |
| Antennas | One on each side, on swivel elbows. `scripts/pocket_concept.py` checks that the case and the raised antennas stay out of the view of every camera, treated as a 13 mm equivalent lens at an assumed position. |

## Circuit board, Rev A

![The circuit board from the top](../../docs/images/pocket-board-top.png)

64 x 81 mm, 4 layers, matte black, all parts on the top. [Schematic (PDF)](../../docs/images/pocket-schematic.pdf).

| Block | Part | What it does |
|---|---|---|
| Main controller | ESP32-S3-WROOM-1 | Bluetooth to the phone, USB, runs everything else |
| Drone Remote ID | ESP32-C5-WROOM-1 | Listens on Wi-Fi, 2.4 and 5 GHz, and Bluetooth |
| Aircraft | ADSBee m1421 | 1090 and 978 MHz from one antenna, through a filter and a two-way splitter |
| Voice | The [USB radio board](../radio-board/README.md)'s airband receiver, turned a quarter turn | 118-137 MHz AM, one channel at a time |
| Battery | BQ25895 | Charges one lithium cell from USB-C and runs the board from either |
| 5 V | TPS61022 | Feeds the voice receiver and the phone charging module |
| 3.3 V | TLV62569 | Feeds the digital parts |
| Phone charging | AP22814A switch and a plug | Turns a ready-made magnetic charging module on and off, so it can pause if it disturbs reception |

**One voice channel, not all.** This board tunes or scans one channel. Hearing every channel at once needs a wideband converter and a programmable chip, which has to be proven on a bench first.

**Splitter.** The calculated loss from the antenna to each input is 3.6 dB at 978 MHz and 3.5 dB at 1090 MHz, of which 3 dB comes from sharing the antenna. Not measured.

**Without a battery.** On paper the board also runs from USB-C alone, so the battery, its plug and the phone charging parts can be left out. Not tested.

### Battery plug, J7

| Pin | 1, 2 | 3 | 4, 5 |
|---|---|---|---|
| | Cell + | 10 kΩ temperature sensor, Semitec 103AT-2 or equal, to cell - | Cell - |

The pack must have its own protection circuit. The board does not protect against a reversed plug. Without the sensor the charger does not charge.

### Parts cost

About $104 a board at one-piece prices, read on 2026-12-25. The ADSBee module is $48 of it. Bare board, assembly, battery, charging module, antennas and case come on top. U6's $2.00 is an allowance, not a price we read.

### Known open points

- **The case does not fit this board yet.** The two plugs stand about 5.5 mm above the board, more than the concept case allows under its stand.
- **Firmware does not exist yet.** It has to set the charger's current limit from the USB-C port's signal, and stop charging the battery when the port is connected to a phone.
- The antennas of both ESP32 modules hang over the board's edge, as Espressif advises. The case around them must stay free of metal.

## What it receives

| | Band | Part | State |
|---|---|---|---|
| Airliners and most other aircraft | 1090 MHz | ADSBee m1421 | Decodes ADS-B and the other Mode S formats, per its data sheet of 2026-12-14 (firmware 0.4.0) |
| Light aircraft and broadcast weather, US | 978 MHz | The same module, second input | Per the same data sheet. |
| Pilots and controllers | 118-137 MHz AM | Rev A: one channel, Si4732 behind a converter. Later: the whole band at once. | Rev A designed, not built. For the later version, [Pluto Airband](https://github.com/juchong/pluto-airband) reports 18 channels at once from 16 MHz of band on a small programmable chip. |
| Drones | Remote ID on Bluetooth and on Wi-Fi at 2.4 and 5 GHz | A second controller, ESP32-C5 | [Rotorscope](https://github.com/holdTheDoorHoid/rotorscope) reports receiving every Remote ID form with ESP32 boards, from its own test transmitter |

Pluto Airband has no license file and Rotorscope is GPL-3.0. We use neither project's code.

**What it cannot show**

- Aircraft and drones that transmit nothing.
- A map position for aircraft that send only altitude and a code. They appear in a list.
- Military UHF voice, long-range HF voice over oceans, and anything encrypted.
- Controllers too far away to hear. A tower's antenna is low, so it fades out long before a high aircraft does.

**Voice to the phone.** Only sent while someone is talking.

## How it connects

| | Data | Power |
|---|---|---|
| No cable (normal use) | Bluetooth LE | The battery charges the phone through the magnets |
| USB-C cable to the phone (option) | USB network adapter | The phone powers the receiver |
| USB-C cable to a charger | Bluetooth LE | The charger refills the battery |

```mermaid
flowchart LR
    A1[978 and 1090 MHz antenna] --> F[Filter and splitter] --> M[ADSBee m1421] -- serial --> E
    A2[118-137 MHz antenna] --> V[Airband receiver] -- digital audio --> E
    A3[Antenna on the module] --> D[ESP32-C5, Remote ID] -- serial --> E
    E[ESP32-S3] <-- Bluetooth LE --> P[iPhone app]
    E <-. USB network, optional .-> U[USB-C port]
    U --> C[Charger] <--> B[Battery]
    C --> E
    C --> S[5 V supply] --> Q[Magnetic charging module] -. power .-> P
```

The USB-C port only takes power in. It does not charge the phone over the cable.

## Still to prove

| Question | Why it matters |
|---|---|
| Can one receiver take in the whole voice band next to a strong airport transmitter? | One strong signal can drown out all channels at once. A single-channel receiver suffers less. |
| Does the Remote ID receiver still hear drones while Bluetooth sends to the phone? | Both use 2.4 GHz, a few centimeters apart |
| Can the airband receiver hear a tower while the coil charges the phone? | The coil and its electronics are noise sources a few millimeters away. If it is too noisy, charging pauses while someone is talking. |
| Is reception good enough with a 15 cm antenna next to a phone? | A quarter wave at 127 MHz is about 59 cm |
| Does Bluetooth carry several voice channels and the aircraft with the phone locked? | The app must keep playing audio to stay awake |
| Do the magnets hold with the antennas on? | A long antenna can twist the pack |
| How warm do the cell and the phone get? | Charging coil, cell and phone are stacked together |

The cell needs its own protection circuit, a temperature sensor and safety test papers. A finished Qi2 charging module is preferred over a new coil design.
