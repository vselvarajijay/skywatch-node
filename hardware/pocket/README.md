# Pocket receiver, concept

> **Concept only.** There is no schematic or circuit board yet, and nothing has been built or tested. It is not certified. Do not use it for navigation, for separating aircraft, or for anything else where safety depends on it.

A magnetic battery pack for the back of an iPhone, with its own receivers. It is meant to pick up aircraft positions, every voice channel of a nearby airport at once, and drone Remote ID, and to send them to an app. It charges the phone while it does so. It has no transmitter on aviation frequencies. Bluetooth and the charging coil do transmit.

![The receiver on the back of a phone](../../docs/images/pocket-phone.jpg)

![Standing on a table](../../docs/images/pocket-stand.jpg)

![Taken apart](../../docs/images/pocket-open.jpg)

*Rendered by script. The phone is a plain block at Apple's published outside size. The parts inside are placeholder blocks.*

| | |
|---|---|
| Size | 71 x 98 x 19.4 mm without antennas |
| Battery | Room for a 62 x 80 x 6.3 mm cell, swelling allowance included. The aim is 5,000 mAh; no cell has been chosen. |
| Phone | Drawn for the iPhone 18 Pro. The magnet position and the lower edge of the camera area are assumptions, to be checked against Apple's drawings. |
| Stand | A folding frame. The phone leans back 30 degrees on its own bottom edge and the frame. |
| Case | Plastic, so that Bluetooth and charging get through |
| Antennas | One on each side, on swivel elbows. `scripts/pocket_concept.py` checks that the case and the raised antennas stay out of the view of every camera, treated as a 13 mm equivalent lens at an assumed position. |

## What it receives

| | Band | Part | State |
|---|---|---|---|
| Airliners and most other aircraft | 1090 MHz | ADSBee m1421 | Decodes ADS-B and the other Mode S formats, per its data sheet of 2026-12-14 (firmware 0.4.0) |
| Light aircraft and broadcast weather, US | 978 MHz | The same module, second input | Per the same data sheet. Needs a filter or splitter so that both inputs share one antenna. |
| Pilots and controllers | 118-137 MHz AM | One converter for the whole band, then a programmable chip that splits out up to 18 channels | Our proposal, not designed. [Pluto Airband](https://github.com/juchong/pluto-airband) reports 18 channels at once from 16 MHz of band on a small programmable chip. |
| Drones | Remote ID on Bluetooth and on Wi-Fi at 2.4 and 5 GHz | A second controller, ESP32-C5 | [Rotorscope](https://github.com/holdTheDoorHoid/rotorscope) reports receiving every Remote ID form with ESP32 boards, from its own test transmitter |

Pluto Airband has no license file and Rotorscope is GPL-3.0. We use neither project's code.

**What it cannot show**

- Aircraft and drones that transmit nothing.
- A map position for aircraft that send only altitude and a code. They appear in a list.
- Military UHF voice, long-range HF voice over oceans, and anything encrypted.
- Controllers too far away to hear. A tower's antenna is low, so it fades out long before a high aircraft does.

**Voice to the phone.** Only channels where someone is talking are sent. The person hears one and the app keeps the rest to replay.

## How it connects

| | Data | Phone charging |
|---|---|---|
| No cable (normal use) | Bluetooth LE | Magnetic coil |
| USB-C cable to the phone (option) | USB network adapter | Over the same cable |
| USB-C cable to a charger | Bluetooth LE | Magnetic coil, while the pack recharges |

```mermaid
flowchart LR
    A1[978 and 1090 MHz antenna] --> M[ADSBee m1421] -- serial --> E
    A2[118-137 MHz antenna] --> V[Filter, amplifier, converter] --> F[Channel splitter] --> E
    A3[Wi-Fi and Bluetooth antenna, inside] --> D[ESP32-C5, Remote ID] -- serial --> E
    E[ESP32-S3] <-- Bluetooth LE --> P[iPhone app]
    E <-. USB network, optional .-> U[USB-C port]
    U <--> C[USB-C controller and charger] <--> B[Battery]
    B --> Q[Charging coil] -. power .-> P
    B --> E
```

**USB-C both ways.** A USB-C port that supplies power normally also acts as the host. Here the pack supplies power but the phone has to stay the host, so the two must swap data roles. That needs a USB Power Delivery controller. The [TPS25751](https://www.ti.com/product/TPS25751) is a candidate: it controls TI battery chargers directly and needs an EEPROM of at least 36 kB. Whether an iPhone accepts the swap is untested. If it does not, the cable still charges and Bluetooth carries the data.

## To prove before drawing a circuit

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
