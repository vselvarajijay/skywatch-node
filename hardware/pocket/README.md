# Pocket receiver, concept

> **Concept only.** There is no schematic or circuit board yet, and nothing has been built or tested. It is not certified. Do not use it for navigation, for separating aircraft, or for anything else where safety depends on it.

A magnetic battery pack for the back of an iPhone, with two radios in it. It receives aircraft positions on 1090 MHz and one tower radio channel on 118-137 MHz, and sends both to an app. It charges the phone while it does so. It has no transmitter on aviation frequencies. Bluetooth and the charging coil do transmit.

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

## How it connects

| | Data | Phone charging |
|---|---|---|
| No cable (normal use) | Bluetooth LE | Magnetic coil |
| USB-C cable to the phone (option) | USB network adapter | Over the same cable |
| USB-C cable to a charger | Bluetooth LE | Magnetic coil, while the pack recharges |

```mermaid
flowchart LR
    A1[1090 MHz antenna] --> M[ADSBee m1421] -- serial --> E
    A2[118-137 MHz antenna] --> V[Airband receiver] -- I2S --> E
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
| Can the airband receiver hear a tower while the coil charges the phone? | The coil and its electronics are noise sources a few millimeters away. If it is too noisy, charging pauses while someone is talking. |
| Is reception good enough with a 15 cm antenna next to a phone? | A quarter wave at 127 MHz is about 59 cm |
| Does Bluetooth carry one voice channel and the aircraft with the phone locked? | The app must keep playing audio to stay awake |
| Do the magnets hold with the antennas on? | A long antenna can twist the pack |
| How warm do the cell and the phone get? | Charging coil, cell and phone are stacked together |

The cell needs its own protection circuit, a temperature sensor and safety test papers. A finished Qi2 charging module is preferred over a new coil design.
