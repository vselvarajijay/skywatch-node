# RF review pack, sensor board Rev C

**Please review the [USB radio board](../radio-board/rf-review.md) instead.** It uses the same receiver with the crystal filter moved, which answers question 1 below. This page stays for reference.

**Rev C is not ready to order. It waits for this review.**

Rev C adds a receive-only 118-137 MHz AM tower radio to a board that sits on a Raspberry Pi 5. It passes KiCad's electrical and design rules, with one accepted warning in the sensor section. No RF engineer has seen it, nothing has been built, and every number here is calculated from datasheets.

What we need from you: an answer to each question under [Please check](#please-check), and anything we missed.

## Signal path

```mermaid
flowchart LR
    J2[SMA] --> D4[ESD part] --> F1[Filter 1] --> U4[LNA PSA4-5043+] --> F2[Filter 2] --> U5[Mixer ADL5350]
    U8[Si5351A, 139.4-158.4 MHz] --> P[6 dB pad] --> U5
    U5 --> A[Switched 30 dB pad] --> U6[IF amplifier MAR-6SM+ and 10 dB pad] --> M[Match] --> FL1[21.4 MHz crystal filter] --> U7[Si4732]
    U7 -- I2S --> Pi[Raspberry Pi 5]
```

| Item | Value |
|---|---|
| Oscillator | High side: channel + 21.4 MHz |
| Oscillator level | About +10 dBm from the Si5351A into 50 Ω, about +4 dBm at the mixer after the pad. The ADL5350 is specified at +4 dBm. |
| IF filter | ECS-96SMF21A15, 15 kHz wide, 1.5 kΩ ends |
| Match | L12 1.8 µH and C24 24 pF take 50 Ω to 1.5 kΩ. R13 ends the filter. L13 tunes out the stray capacitance and the Si4732's input. |
| Gain setting | Two PE4259 switches, U9 and U10, put a 30 dB pad in the path before the IF amplifier. Software controls them. High gain at power-up. |
| Bypass | Fit R12, remove U6 and R11 to skip the IF amplifier. The switched pad still works. |
| Shield | Laird BMI-S-203 over the antenna filter, LNA, mixer and IF amplifier. The oscillator, crystal filter and Si4732 are outside. |
| Stack | 4 layers, JLC04161H-7628. In1 and In2 are ground only. |
| Antenna track | 0.30 mm, 0.30 mm gap, 0.21 mm above In1: 50 Ω calculated |
| Supply | 5 V from the header through a ferrite bead and an LP5907. Roughly 0.1 A, an estimate. |

## Budget

Run `python3 scripts/radio_budget.py` to repeat this. Typical parts at high gain, in dB:

| Stage | Gain | Noise figure | Total gain | Total noise figure |
|---|---|---|---|---|
| Connector and ESD part | -0.1 | 0.1 | -0.1 | 0.1 |
| Filter 1 | -2.5 | 2.5 | -2.6 | 2.6 |
| LNA | 23.8 | 0.7 | 21.2 | 3.3 |
| Filter 2 | -2.5 | 2.5 | 18.7 | 3.3 |
| Mixer | -6.7 | 6.7 | 12.0 | 3.4 |
| Switched pad, high gain | -0.7 | 0.7 | 11.3 | 3.4 |
| IF amplifier and pad | 11.8 | 2.5 | 23.1 | 3.5 |
| IF match | -1.2 | 1.2 | 21.9 | 3.5 |
| Crystal filter | -2.0 | 2.0 | 19.9 | 3.6 |

Carrier needed at the antenna for 10 dB signal-to-noise with 30 % AM, against a goal of about 1 µV:

| Case | High gain | Low gain | High gain, IF amplifier bypassed |
|---|---|---|---|
| Typical | 0.56 µV | 5.6 µV | 0.65 µV |
| Every part poor | 0.76 µV | 13 µV | 1.35 µV |
| Every part poor, and the Si4732 6 dB worse at 21.4 MHz | 0.91 µV | 22 µV | 2.38 µV |

Low gain adds 30.7 dB of loss before the IF amplifier, so its total gain is -10.8 dB and its total noise figure 23.7 dB.

## Overload

The carrier level at the antenna that overloads each stage, and how close a 5 W handheld can be before it does. The distances assume free space, a clear view and antennas without gain, so a real one may differ a lot.

| Stage | High gain | | Low gain | |
|---|---|---|---|---|
| LNA | -9.7 dBm | 41 m | **-9.7 dBm** | **41 m** |
| Mixer | -4.2 dBm | 22 m | -4.2 dBm | 22 m |
| IF amplifier | **-33.7 dBm** | **644 m** | -3.1 dBm | 19 m |
| Si4732 | -32.1 dBm | 534 m | -1.5 dBm | 16 m |

The amplifier and mixer figures are datasheet 1 dB compression, less 5.3 dB for the peaks of 85 % modulation. The Si4732 figure is its 300 mV large-signal limit.

**Why a switched pad, and why there.** At high gain the IF amplifier overloads first, 1.6 dB before the Si4732. Everything ahead of it has 24 dB more room.

- Attenuation after the IF amplifier would not help, because the amplifier itself is the first limit.
- Switching the IF amplifier out would remove only 11.8 dB. The Si4732 would still overload within about 140 m.
- A 30 dB pad before the IF amplifier protects both. The LNA becomes the limit, at about 41 m. More attenuation there would gain nothing.
- A pad before the LNA would protect the LNA too, but its switches would add noise to every weak signal.

**Control.** The I2C expander has no free pin. The Si4732's own GPO2 output is free and next to the path, so software sets the gain through the receiver chip. R26 holds it low, which gives high gain at power-up and the level the chip needs at reset to select I2C. R27 and C36 filter the line before it reaches the switches.

**Software.** `tower_radio.py` starts at high gain and reads the chip's signal level ten times a second. It drops to low gain at 95 dBµV, about -47 dBm at the antenna and 13 dB before the first overload. It returns after half a second below 58 dBµV. So the first tenth of a second of a strong transmission can be distorted. Both thresholds are calculated and need checking on a real board.

Each bandpass filter, with 2 % coils and 5 % capacitors:

| MHz | 88 | 100 | 108 | 118 | 127.5 | 137 | 160.8 | 170.3 | 179.8 |
|---|---|---|---|---|---|---|---|---|---|
| Nominal loss, dB | 29.6 | 17.9 | 8.2 | 2.7 | 2.2 | 2.5 | 17.7 | 23.7 | 28.4 |
| Least, dB | 27.5 | 14.6 | 5.1 | 2.4 | 2.2 | 2.2 | 14.2 | 20.7 | 25.8 |
| Most, dB | 31.7 | 21.0 | 12.0 | 3.6 | 3.1 | 3.2 | 20.7 | 26.2 | 30.6 |

The image is at the channel + 42.8 MHz. With both filters it is about 35 dB down at 160.8 MHz and 57 dB down at 179.8 MHz.

## Please check

Most important first.

1. **Strong signals on other channels.** The crystal filter comes after the IF amplifier, so a strong handheld anywhere in the band can overload the amplifier while the Si4732 reports a weak signal. Automatic gain cannot see that. `--gain low` is a manual way out. Should the crystal filter, or another one, come before the IF amplifier?
2. **Switched pad.** Is 30 dB right, and are two PE4259 switches a good choice at 21.4 MHz? They are specified from 10 MHz, but most of their figures are at 1 GHz. The far side of the pad, net ATT_OUT, crosses under the other path on the bottom layer. Is the LNA limit of about 41 m acceptable, and is the crystal filter's own power limit, which ECS does not give, respected?
3. **Si4732 at 21.4 MHz.** Its AM sensitivity is specified at 520 kHz. The figure at 21.4 MHz is our assumption, and the result depends on it.
4. **LNA stability and match.** The PSA4-5043+ works from 50 MHz and has a poor input match at the low end. It sees a narrow filter on each side, so its load is far from 50 Ω outside the band. Does it need a resistor or other loading?
5. **FM broadcast.** One filter alone takes only about 8 dB off 108 MHz and 18 dB off 100 MHz before the LNA. Is that enough near an FM transmitter?
6. **Image rejection.** Is about 35 dB enough at the bottom of the band? 160.8 MHz is used by land and marine radio.
7. **Oscillator leakage.** The oscillator starts at 139.4 MHz, just above the filters' passband, so they barely attenuate it. The ADL5350's LO-to-RF leakage is 13 dBc at 780 MHz, and the LNA's reverse isolation is the main barrier to the antenna. Will it meet the receiver emission limits where it is used?
8. **Mixer below its specified range.** The ADL5350 datasheet's main tables are for 850 and 1950 MHz. L8, C15, L9, C16 and L10 are scaled from its lower-frequency circuit. Please check the values.
9. **Mixer ground.** The paddle has ground vias around it, none under it.
10. **IF match.** L12 and L13 have wide tolerances. Is a trimmer or a different network needed? The crystal filter's response depends on its end impedances.
11. **Crystal filter footprint.** ECS does not give the height of the two middle pads. We used 2.0 mm. Compare it with a real part.
12. **Known spurs.** The 27 MHz crystal's fifth harmonic falls on 135.0 MHz, which is inside the band. The Si5351A's fractional spurs are not modelled.
13. **Digital noise.** The Si4732 shares its I2C bus with a button that is read ten times a second. I2S clocks run next to it through 1 kΩ resistors. Should the button be read less often while the radio is on?
14. **Shield.** Tracks pass through the gaps in the frame on the top layer. Is the oscillator, outside the shield, well enough separated from the antenna filter?
15. **IF amplifier bias.** U6 is fed from filtered 5 V, not from the low-noise regulator, through 94 Ω. Is the supply noise acceptable?

## Measuring a prototype

Feed the SMA from a signal generator through its calibrated output. Use a high-impedance probe, because a 50 Ω one loads the circuit. With -60 dBm at the antenna on the tuned channel, expect:

| Test point | After | Frequency | High gain | Low gain |
|---|---|---|---|---|
| TP1 | Filter 1 | Channel | -63 dBm | the same |
| TP2 | LNA | Channel | -39 dBm | the same |
| TP3 | Mixer | 21.4 MHz | -48 dBm | the same |
| TP4 | IF amplifier and pad | 21.4 MHz | -37 dBm | -68 dBm |
| TP5 | Regulator | DC | 3.3 V | 3.3 V |
| TP6 | Ground | | | |

## Files

`make export BOARD=rev-c` writes one zip with this page, the schematic as PDF, the Gerber files, the BOM and the placement file. The KiCad project is `pi_sensor_board.kicad_pro` in this folder. `scripts/layout_rev_c.py` holds the hand-placed RF tracks.

## Datasheets

- [ADL5350, Rev. 0](https://www.analog.com/media/en/technical-documentation/data-sheets/ADL5350.pdf). A preliminary version with other limits is also in circulation: check for "Rev. 0" in the footer.
- [PSA4-5043+](https://www.minicircuits.com/pdfs/PSA4-5043+.pdf)
- [MAR-6SM+](https://www.minicircuits.com/pdfs/MAR-6SM+.pdf)
- [PE4259](https://www.psemi.com/pdf/datasheets/pe4259ds.pdf)
- [Si4732-A10](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/data-sheets/Si4732-A10.pdf) and its [programming guide, AN332](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/application-notes/AN332.pdf)
- [Si5351](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/data-sheets/Si5351-B.pdf) and its [register guide, AN619](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/application-notes/AN619.pdf)
- [LP5907](https://www.ti.com/lit/ds/symlink/lp5907.pdf)
- [ECS-96SMF21A15](https://www.digikey.com/en/products/detail/ecs-inc/ECS-96SMF21A15/274089)
- [BMI-S-203-F frame](https://www.digikey.com/en/products/detail/laird-technologies-emi/BMI-S-203-F/2175890) and [BMI-S-203-C cover](https://www.digikey.com/en/products/detail/laird-technologies-emi/BMI-S-203-C/2175916)
