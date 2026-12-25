# Pocket receiver

> **Do not order yet.** The circuit board passes KiCad's electrical and design rules (DRC). It has not been manufactured, tested on hardware, or reviewed by an electrical engineer, and the [RF review](rf-review.md) comes first. The case is a concept. It is not certified. Do not use it for navigation, for separating aircraft, or for anything else where safety depends on it.

A small receiver that sits on the back of an iPhone with magnets, or stands on its own nearby. It is meant to pick up aircraft positions, one airport voice channel at a time, and drone Remote ID, and to send them to an app over Bluetooth. It runs from USB-C, for example from a power bank. It has no battery and does not charge the phone. It has no transmitter on aviation frequencies. Bluetooth does transmit.

**The pictures of the case are out of date.** They show the earlier version with a battery and phone charging. The case has not been redrawn for this board.

![The receiver on the back of a phone](../../docs/images/pocket-phone.jpg)

![Standing on a table](../../docs/images/pocket-stand.jpg)

![Taken apart](../../docs/images/pocket-open.jpg)

*Rendered by script. The phone is a plain block at Apple's published outside size. The parts inside are placeholder blocks.*

| | |
|---|---|
| Size | Earlier concept: 71 x 98 x 19.4 mm without antennas. Without the battery it can be thinner. |
| Phone | Drawn for the iPhone 18 Pro. The magnet position and the lower edge of the camera area are assumptions, to be checked against Apple's drawings. |
| Stand | A folding frame. The phone leans back 30 degrees on its own bottom edge and the frame. |
| Case | Plastic, so that Bluetooth gets through |
| Antennas | In the concept, one on each side, on swivel elbows. `scripts/pocket_concept.py` checks that the case and the raised antennas stay out of the view of every camera, treated as a 13 mm equivalent lens at an assumed position. The third antenna, for drones, is not drawn yet. |

## Circuit board, Rev B

![The circuit board from the top](../../docs/images/pocket-board-top.png)

64 x 81 mm, 4 layers, matte black, all parts on the top. Rev A, with a battery, its charger and phone charging, is in the git history at commit 0096eb0. [Schematic (PDF)](../../docs/images/pocket-schematic.pdf).

| Block | Part | What it does |
|---|---|---|
| Main controller | ESP32-S3-WROOM-1 | Bluetooth to the phone, USB, runs everything else |
| Drone Remote ID | ESP32-C5-WROOM-1U | Listens on Wi-Fi, 2.4 and 5 GHz, and Bluetooth. A cable from the socket on the module leads to its own antenna. |
| Aircraft | ADSBee m1421 | 1090 and 978 MHz from one antenna. A PSA4-5043+ amplifier comes right after the antenna's input filter, then a splitter, then one narrow filter per band: TA0970A and TA0689A. |
| Voice | The [USB radio board](../radio-board/README.md)'s airband receiver, turned a quarter turn | 118-137 MHz AM, one channel at a time |
| 3.3 V | TLV62569 | Feeds the digital parts from USB-C's 5 V |
| Quiet 3.3 V | Two LP5907 | One for the voice receiver, one for the aircraft amplifier |

**One voice channel, not all.** This board tunes or scans one channel. Hearing every channel at once needs a wideband converter and a programmable chip, which has to be proven on a bench first.

**Aircraft reception.** Rev A split the antenna's signal before amplifying it. Rev B amplifies first. Calculated, not measured:

| If the ADSBee's own noise figure is | 4 dB | 8 dB | 12 dB |
|---|---|---|---|
| Rev A, whole receiver at 1090 MHz | 7.5 dB | 11.5 dB | 15.5 dB |
| Rev B, whole receiver at 1090 MHz | 1.7 dB | 2.3 dB | 3.6 dB |

The module's noise figure is not published, so the table shows a range. 978 MHz comes out within 0.4 dB of these figures. Lower noise gives more range only until the horizon or a building is in the way, and only where radio noise from outside does not dominate.

**Larger antennas.** The aircraft and voice inputs are standard SMA connectors, so a cable to an antenna on a window, mast or roof fits. Every dB lost in the cable is lost range, so use short or low-loss cable. The board has no lightning protection: an outdoor antenna needs its own arrester and grounding. The board does not send power up the cable.

**Power.** USB-C at 5 V. We estimate about 1.5 W, not measured. Some power banks switch off when little current is drawn.

### Parts cost

About $103 a board at one-piece prices, read on 2026-12-25. The ADSBee module is $48 of it. Bare board, assembly, antennas, the drone antenna's cable and the case come on top. U6's $2.00 is an allowance, not a price we read.

### Known open points

- **There is no case for this board yet.** It needs a hole for the drone antenna's connector, clear of the cameras.
- **Firmware does not exist yet.** It has to show clearly when a receiver or the link to the phone has stopped, so that an empty map is never mistaken for an empty sky.
- The main controller's antenna hangs over the board's bottom edge, as Espressif advises. The case around it must stay free of metal.

## What it receives

| | Band | Part | State |
|---|---|---|---|
| Airliners and most other aircraft | 1090 MHz | ADSBee m1421 | Decodes ADS-B and the other Mode S formats, per its data sheet of 2026-12-14 (firmware 0.4.0) |
| Light aircraft and broadcast weather, US | 978 MHz | The same module, second input | Per the same data sheet. |
| Pilots and controllers | 118-137 MHz AM | Now: one channel, Si4732 behind a converter. Later: the whole band at once. | Designed, not built. For the later version, [Pluto Airband](https://github.com/juchong/pluto-airband) reports 18 channels at once from 16 MHz of band on a small programmable chip. |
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
| USB-C cable to a power bank or charger (normal use) | Bluetooth LE | The power bank or charger |
| USB-C cable to the phone (option) | USB network adapter | The phone |

```mermaid
flowchart LR
    A1[978 and 1090 MHz antenna] --> F[Amplifier, splitter, filters] --> M[ADSBee m1421] -- serial --> E
    A2[118-137 MHz antenna] --> V[Airband receiver] -- digital audio --> E
    A3[2.4 and 5 GHz antenna] --> D[ESP32-C5, Remote ID] -- serial --> E
    E[ESP32-S3] <-- Bluetooth LE --> P[iPhone app]
    E <-. USB network, optional .-> U[USB-C port]
    U -- 5 V --> S[3.3 V supplies] --> E
```

The USB-C port only takes power in. It does not charge the phone.

## Still to prove

| Question | Why it matters |
|---|---|
| Can one receiver take in the whole voice band next to a strong airport transmitter? | One strong signal can drown out all channels at once. A single-channel receiver suffers less. |
| Does the Remote ID receiver still hear drones while Bluetooth sends to the phone? | Both use 2.4 GHz, a few centimeters apart |
| Does the phone's own transmitter disturb the aircraft amplifier? | It is centimeters away and far stronger than any aircraft. If it does, use the receiver away from the phone. |
| Is reception good enough with a 15 cm antenna next to a phone? | A quarter wave at 127 MHz is about 59 cm |
| Does Bluetooth carry several voice channels and the aircraft with the phone locked? | The app must keep playing audio to stay awake |
| Do the magnets hold with the antennas on? | A long antenna can twist the receiver |
