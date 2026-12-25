# USB radio board, Rev A

> **Do not order: RF review pending.** See [rf-review.md](rf-review.md). The board passes KiCad's rule checks. It has not been manufactured, tested on hardware, or reviewed by an electrical engineer.
>
> It is not certified. Do not use it for navigation, for separating aircraft, or for anything else where safety depends on it.

A test board for the radio end of the [airspace dev kit](../airspace-dev-kit/README.md). It plugs into an unmodified Jetson Orin Nano Developer Kit with one USB cable. It receives tower radio on 118-137 MHz AM and aircraft positions on 1090 MHz, and has a jack for the user's own handheld radio. **It has no transmitter.**

100 x 68.5 mm, 4 layers. It replaces sensor board Rev C for the RF review.

![Top of the USB radio board](../../docs/images/radio-board-top.png)

*Rendered from the KiCad files. U5, U6, U24, FL1, T1, T2, J6 and the shield show only pads where KiCad has no 3D model.*

| File | What it is |
|---|---|
| `parts.json` | Every part, part number and connection. Edit this one. |
| [parts-and-cost.md](parts-and-cost.md) | Prices, stock and the cost of five boards |
| [rf-review.md](rf-review.md) | Budget, open questions and expected measurements for the reviewer |
| [Test plan](../../docs/radio-board-test-plan.md) | Limits set before building, and what each result changes |
| `airband-routing.json` | Fine tracks inside the airband block |
| `routing.json` | Fine tracks everywhere else. Both files were written by an automatic router. |
| `radio_board.kicad_*` | Written by `make generate BOARD=radio`. Do not edit by hand. |
| `skywatch.kicad_sym`, `skywatch.pretty/` | Symbols and footprints KiCad does not have |
| `builder-notes.txt` | Goes to the board maker with the export |

[Schematic as PDF](../../docs/images/radio-schematic.pdf). Firmware is in [firmware/radio-board](../../firmware/radio-board).

```mermaid
flowchart LR
    J2[SMA, 118-137 MHz] --> AIR[Airband block] -- I2S --> U22
    J3[SMA, 1090 MHz] --> HP[High-pass filter] --> U24[ADSBee m1421] -- serial --> U22
    U22[RP2040] <-- USB-C --> PC[Dev kit]
    U22 <-- transformers --> J6[Handheld jack]
    U22 -- edges only --> CUT[Push-to-talk cutoff] --> K1[Isolated contact] --> J6
```

## On the computer

The board shows up as a USB sound card and two USB serial ports. Stock JetPack has drivers for both in its kernel settings; this has not been tried on a dev kit.

| Device | Carries |
|---|---|
| Sound card, 48 kHz | In: tower (left), handheld (right). Out: audio to the handheld. |
| Serial port 1 | Text commands and timing |
| Serial port 2 | ADS-B in Beast format |

```
python3 software/radio_board.py flash radio_board.uf2     # load the firmware
python3 software/radio_board.py status
python3 software/radio_board.py record 118.300 --seconds 60 --output session
```

`record` writes `tower.wav`, `adsb.jsonl` and `session.json`. **Shared timestamps:** each ADS-B message gets the computer's clock time on arrival. Once a second the board reports which audio frame it has just captured, and that is saved as computer time too. `frame_time()` in `radio_board.py` turns any audio frame into a time. The aim is agreement within 50 ms. It has not been measured, and the receiver chip adds a small delay that nobody has measured either.

## Reusing the airband receiver

[`scripts/airband_block.py`](../../scripts/airband_block.py) holds the airband receiver as one block with its own coordinates: placement, RF tracks and fine routing. `placed_at(x, y)` returns it anywhere on another board. The carrier can use it unchanged if it keeps ground on the two layers below and the antenna connector at the board edge.

## Changes from Rev C

These were confirmed before reuse:

| Question | Answer |
|---|---|
| Does the Si4732's GPO2 level at reset agree with I2C mode? | **Yes.** Skyworks AN332, table 15: GPO1 high and GPO2 low select I2C when reset ends. Rev C's 10 kΩ resistor already held GPO2 low, so Rev C has no fault. Here GPO2 no longer controls the gain, and both pins have their own resistors. The microcontroller switches the gain. |
| Where is the crystal filter? | **Moved ahead of the IF amplifier.** On Rev C it came after. |
| Does an off-channel handheld overload it? | **Much less, by calculation.** A 5 W handheld 100 kHz or more off channel overloads the receiver within 41 m instead of 644 m. 25 kHz off: 80 m at high gain. On the same channel the high-gain limit is still about 630 m, so automatic low gain stays. |

The filter does not remove the handheld's own noise on your channel. [rf-review.md](rf-review.md#overload) has the numbers. Also new: a limiter ahead of the first amplifier.

## ADS-B receiver

The module is an [ADSBee m1421](https://pantsforbirds.com/product/adsbee-m1421/). It is the least proven part: it launched in August 2026.

| | Checked 2026-12-24 |
|---|---|
| License | Firmware and schematic are GPL-3.0. We buy the finished module and copy nothing. The vendor has not been asked whether it may go into a product. |
| Price | $48 for 1-9, $45 for 10-99, $42 for 100-999. The page's range goes up to $75, which appears to be the US-made version. |
| Stock | The page had an order button but no count when last read. An earlier reading the same day gave 130 and 7 for its two versions. |
| Lead time | Not stated |
| FCC | No certification as a transmitter. Its other two radio pins are not connected here. |

**Swapping it:** leave U24 off and wire another 3.3 V serial receiver to J5. J5 has 3.3 V, 5 V, ground, data both ways and reset. That receiver brings its own antenna connector. `adsb baud` sets the speed. With U24 fitted, `adsb hold` keeps it in reset instead.

## Handheld jack

**Test with an LED or a meter only. Never connect a live radio to this prototype.**

J6 is an M8 A-coded 8-pin female connector. It stands upright and passes through the case lid.

| Pin | Signal | Cable color, Phoenix 1404137 |
|---|---|---|
| 1, 2 | Audio from the radio, 600 Ω transformer, 150 Ω load | White, brown |
| 3, 4 | Audio to the radio's microphone input, second transformer, at most about 0.4 V rms by calculation | Green, yellow |
| 5, 6 | Push-to-talk: an isolated contact, 60 V and 0.5 A at most | Grey, pink |
| 7, 8 | Not connected | Blue, red |

A copper-free gap separates the jack from the rest of the board. The parts across it are rated for 2,000 V (T1, T2) and 3,750 V (K1). The gap itself has not been tested or assessed as a safety barrier.

### How push-to-talk stays off

The contact closes only while the microcontroller keeps toggling one pin. That signal passes through a capacitor, so a pin stuck high or low does nothing.

| Event | What opens the contact |
|---|---|
| Power-up, reset | Nothing toggles the pin yet |
| Firmware crash | The toggling stops, and the contact opens about 10 ms later |
| Firmware keeps toggling by mistake | A separate timer chip, U28, opens it after 22-28 s and keeps it open until the toggling stops |
| Computer stops, tool closes, USB unplugged | The firmware needs a "still talking" message every 0.3 s |
| Someone talks too long | The firmware stops at 20 s |
| Cable unplugged, power lost | The contact is open without power |

All times are calculated and wait for a test. The cutoff has two single points of failure: a relay contact that welds shut, or a NOR gate that fails high. The test plan checks the first at every start.

`python3 software/radio_board.py talk` starts a transmission only when someone presses Enter at a terminal, once for each transmission. It refuses piped input, and the firmware gives out one token per transmission. **Software cannot prove that a person pressed the key.** Another program with access to the serial port could send the same commands. Keep the cable unplugged when nobody is there.

The tower audio is muted while the contact is closed. The handheld's audio input keeps working.

## Design notes

- **RP2040.** Its core regulator is linear, not switching. It runs at 96 MHz from RAM, which keeps the main clock's harmonics out of the airband, the oscillator's range and 1090 MHz, and keeps the flash chip quiet. Its 12 MHz crystal does have harmonics on 120 and 132 MHz.
- **3.3 V layer.** The second inner layer carries 3.3 V under the digital half. Under both receivers it is ground.
- **D23 is an ordinary silicon diode on purpose.** It stops the timer by holding a 1 MΩ node high. A Schottky diode's leakage could disturb that node while it runs.
- **USB identity.** The firmware uses pid.codes' shared test ID, 1209:0001. Boards that leave your bench need their own.
- **K1's pins.** Toshiba numbers them 1, 3, 4, 6. The footprint numbers the same four corners 1, 2, 3, 4.

## Datasheets

- [ADSBee m1421](https://pantsforbirds.com/product/adsbee-m1421/), [RP2040](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf), [RP2040 hardware design](https://datasheets.raspberrypi.com/rp2040/hardware-design-with-rp2040.pdf)
- [CDM805 connector](https://www.sameskydevices.com/product/resource/cdm805.pdf), [SM-LP-5001](https://datasheet.lcsc.com/datasheet/pdf/f53ae05b37219b01e268e47e50c3089f.pdf?productCode=C840532), [TLP172AM](https://datasheet.lcsc.com/datasheet/pdf/e218c185f9de7d12e9901cb4aacd6b92.pdf?productCode=C2152276), [CD74HC4060](https://www.ti.com/lit/ds/symlink/cd74hc4060.pdf)
- The airband parts are listed in [rf-review.md](rf-review.md#datasheets)
