# RF review pack, USB radio board Rev A

**Do not order: RF review pending.** This pack replaces the one for sensor board Rev C.

The board receives 118-137 MHz AM and 1090 MHz ADS-B next to a Jetson. It passes KiCad's electrical and design rules with no exceptions. No RF engineer has seen it, nothing has been built, and every number here is calculated from datasheets.

What we need from you: an answer to each question under [Please check](#please-check), and anything we missed.

## Airband signal path

```mermaid
flowchart LR
    J2[SMA] --> D4[ESD part] --> F1[Filter 1] --> D5[Limiter] --> U4[LNA PSA4-5043+] --> F2[Filter 2] --> U5[Mixer ADL5350]
    U8[Si5351A, 139.4-158.4 MHz] --> P[6 dB pad] --> U5
    U5 --> A[Switched 30 dB pad] --> M1[Match up] --> FL1[21.4 MHz crystal filter] --> M2[Match down] --> U6[IF amplifier MAR-6SM+ and 6 dB pad] --> M3[Match] --> U7[Si4732]
    U7 -- I2S --> U22[RP2040]
```

| Item | Value |
|---|---|
| Oscillator | High side: channel + 21.4 MHz. About +4 dBm at the mixer after the pad. |
| IF filter | ECS-96SMF21A15, 15 kHz wide, 1.5 kΩ ends, now ahead of the IF amplifier |
| Matches | 1.8 µH and 24 pF between 50 Ω and 1.5 kΩ, three times: L14/C37, L15/C38, L12/C24. R13 ends the last one. |
| Limiter | D5, BAV99T, two diodes to ground in opposite directions after filter 1. L3 gives them a DC path. |
| Gain setting | Two PE4259 switches and a 30 dB pad after the mixer. The microcontroller controls them. High gain at power-up. |
| Shield | Laird BMI-S-203 over the antenna filter, LNA, mixer, crystal filter and IF amplifier. The oscillator and Si4732 are outside. |
| Stack | 4 layers, JLC04161H-7628. In1 is ground everywhere. In2 is ground under both receivers and 3.3 V under the digital half. |
| Antenna tracks | 0.30 mm, 0.30 mm gap, 0.21 mm above In1: 50 Ω calculated |

## Budget

Run `python3 scripts/radio_budget.py radio` to repeat this. Typical parts at high gain, in dB:

| Stage | Gain | Noise figure | Total gain | Total noise figure |
|---|---|---|---|---|
| Connector and ESD part | -0.1 | 0.1 | -0.1 | 0.1 |
| Filter 1 | -2.5 | 2.5 | -2.6 | 2.6 |
| LNA | 23.8 | 0.7 | 21.2 | 3.3 |
| Filter 2 | -2.5 | 2.5 | 18.7 | 3.3 |
| Mixer | -6.7 | 6.7 | 12.0 | 3.4 |
| Switched pad, high gain | -0.7 | 0.7 | 11.3 | 3.4 |
| Match up | -1.2 | 1.2 | 10.1 | 3.5 |
| Crystal filter | -2.0 | 2.0 | 8.1 | 3.6 |
| Match down | -1.2 | 1.2 | 6.9 | 3.7 |
| IF amplifier and pad | 15.7 | 2.5 | 22.6 | 4.0 |
| Match to the Si4732 | -1.2 | 1.2 | 21.4 | 4.0 |

The limiter's loss is not included. Carrier needed at the antenna for 10 dB signal-to-noise with 30 % AM:

| Case | High gain | Low gain |
|---|---|---|
| Typical | 0.58 µV | 8.0 µV |
| Every part poor | 0.91 µV | 22 µV |
| Every part poor, and the Si4732 6 dB worse at 21.4 MHz | 1.04 µV | 28 µV |

The goal is about 1 µV. The worst case misses it by 4 %.

## Overload

How close a 5 W handheld can be before something overloads. Free space, clear view, antennas without gain.

| Handheld is on | High gain | First limit | Low gain | First limit |
|---|---|---|---|---|
| The same channel | 632 m | Si4732 | 41 m | LNA |
| 25 kHz off | 80 m | Si4732 | 41 m | LNA |
| 100 kHz off or more | 41 m | LNA | 41 m | LNA |

On Rev C every row was 644 m at high gain. ECS guarantees 18 dB at 25 kHz. The 42 dB used at 100 kHz is our extrapolation of the filter's slope.

**What the filter cannot fix.** A handheld also sends noise outside its channel. At the most the European standard allows, the weakest usable signal becomes:

| Handheld | At 100 m | At 600 m |
|---|---|---|
| 25 kHz off | 312 µV | 52 µV |
| 100 kHz off or more | 7.7 µV | 1.4 µV |

**Damage.** A 5 W handheld 1 m away puts about +22 dBm into the antenna. The LNA's limit is +23 dBm for five minutes, hence D5.

**Automatic gain.** Low gain at 98 dBµV at the Si4732, 11 dB before the first overload. Back to high gain below 62 dBµV for half a second. Both are calculated.

Each bandpass filter, with 2 % coils and 5 % capacitors, is the same as on Rev C:

| MHz | 88 | 100 | 108 | 118 | 127.5 | 137 | 160.8 | 170.3 | 179.8 |
|---|---|---|---|---|---|---|---|---|---|
| Nominal loss, dB | 29.6 | 17.9 | 8.2 | 2.7 | 2.2 | 2.5 | 17.7 | 23.7 | 28.4 |
| Least, dB | 27.5 | 14.6 | 5.1 | 2.4 | 2.2 | 2.2 | 14.2 | 20.7 | 25.8 |

## ADS-B path

SMA, ESD part, then 2.7 pF, 6.8 nH to ground and 2.7 pF into the module's 1090 MHz pin. Calculated: about 0.2 dB loss at 1090 MHz and more than 49 dB at 118-137 MHz. The module has its own amplifier and filter. Its vendor claims -89 dBm.

## Please check

Most important first.

1. **Limiter.** Does a pair of BAV99T diodes right after filter 1 protect the LNA enough? Do they add distortion near a transmitter? About 3 pF across that point also shifts the filter slightly.
2. **Oscillator leakage.** The US limit at the antenna connector is 2 nW, -57 dBm (47 CFR 15.111). The oscillator is at about +4 dBm at the mixer, and the ADL5350 leaks it to its RF port at 13 dBc at 780 MHz. The LNA's reverse isolation is the main barrier, and we have no figure for it at 140-158 MHz.
3. **Crystal filter first.** Is the filter's power limit, which ECS does not give, respected at high gain? Are 1.8 µH and 24 pF the right match on both sides, with real tolerances?
4. **Noise from the Jetson.** What would you add now? The [test plan](../../docs/radio-board-test-plan.md) measures it.
5. **Digital tracks near the receivers.** Serial and control tracks pass above the shield can and under the ADS-B module, on the top layer. Is that acceptable?
6. **Supply layer.** In2 changes from ground to 3.3 V between the digital half and the receivers. Signals on the bottom layer cross that edge. Does it need stitching capacitors?
7. **Switched pad.** Is 30 dB right, and are two PE4259 switches a good choice at 21.4 MHz?
8. **Si4732 at 21.4 MHz.** Its AM sensitivity is specified at 520 kHz. The figure at 21.4 MHz is our assumption.
9. **LNA stability and match.** It sees a narrow filter on each side, so its load is far from 50 Ω outside the band. Does it need loading?
10. **FM broadcast.** One filter takes only about 8 dB off 108 MHz before the LNA. Is that enough near an FM transmitter?
11. **Image rejection.** About 35 dB at 160.8 MHz, the worst case. Enough?
12. **Mixer below its specified range.** L8, C15, L9, C16 and L10 are scaled from its lower-frequency circuit.
13. **Known spurs.** 120.0 and 132.0 MHz from the RP2040's 12 MHz crystal, 135.0 MHz from the 27 MHz crystal, 125.0 MHz from gigabit Ethernet nearby. 3.072 MHz audio clock harmonics fall across the band.
14. **Crystal filter footprint.** ECS does not give the height of the two middle pads. We used 2.0 mm.
15. **Isolation gap.** Transformers, relay and a copper-free area at the jack. Antenna grounds and USB ground are joined. Is the handheld's cable shield, which is left open, right?
16. **1090 MHz match.** The high-pass filter is ideal-part arithmetic. Check it with real parasitics.

## Measuring a prototype

Feed J2 from a signal generator. Use a high-impedance probe. With -60 dBm at the antenna on the tuned channel, expect:

| Test point | After | Frequency | High gain | Low gain |
|---|---|---|---|---|
| TP1 | Filter 1 | Channel | -63 dBm | the same |
| TP2 | LNA | Channel | -39 dBm | the same |
| TP3 | Mixer | 21.4 MHz | -48 dBm | the same |
| TP4 | IF amplifier and pad | 21.4 MHz | -37 dBm | -68 dBm |
| TP5 | Radio regulator | DC | 3.3 V | 3.3 V |
| TP6, TP11 | Ground | | | |

Then measure the oscillator at J2 with a spectrum analyzer, with the board tuned to 118, 127.5 and 137 MHz. Limit: -57 dBm.

## Files

`make export BOARD=radio` writes one zip with this page, the schematic as PDF, the Gerber files, the BOM and the placement file. Hand-placed RF tracks are in `scripts/airband_block.py` and `scripts/layout_radio.py`.

## Datasheets

- [ADL5350, Rev. 0](https://www.analog.com/media/en/technical-documentation/data-sheets/ADL5350.pdf), [PSA4-5043+](https://www.minicircuits.com/pdfs/PSA4-5043+.pdf), [MAR-6SM+](https://www.minicircuits.com/pdfs/MAR-6SM+.pdf), [PE4259](https://www.psemi.com/pdf/datasheets/pe4259ds.pdf)
- [Si4732-A10](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/data-sheets/Si4732-A10.pdf), [AN332](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/application-notes/AN332.pdf), [Si5351](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/data-sheets/Si5351-B.pdf), [AN619](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/application-notes/AN619.pdf)
- [ECS-96SMF21A15](https://www.digikey.com/en/products/detail/ecs-inc/ECS-96SMF21A15/274089), [BMI-S-203-F](https://www.digikey.com/en/products/detail/laird-technologies-emi/BMI-S-203-F/2175890), [ADSBee m1421](https://pantsforbirds.com/product/adsbee-m1421/), [LP5907](https://www.ti.com/lit/ds/symlink/lp5907.pdf)
