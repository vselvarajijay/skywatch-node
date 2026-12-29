# RF review pack, Rev D

**Do not order.** The Rev D circuit is unbuilt. The layout has received preliminary feedback. Independent review of the circuit and routing trial remains open.

Start with the [engineering review brief](../docs/rev-e/engineering-review.md) and the native KiCad project. Please record the evidence for each answer under [Please check](#please-check) and flag anything we missed.

## Aircraft antenna

J3, static protection D21, a low-pass filter FL4 ([LFCN-1200+](https://www.minicircuits.com/pdfs/LFCN-1200%2B.pdf), at most 1 dB up to 1200 MHz), a high-pass filter (C60 2.7 pF, L20 6.8 nH, C61 2.7 pF), amplifier U46 (PSA4-5043+ at 3.3 V, fed through L35 47 nH), a two-way splitter made of single parts (C100 4.3 pF, L30 and L31 11 nH, C101 and C102 2.2 pF, R101 100 ohm), then one SAW filter per band (FL2 TA0970A for 1090 MHz, FL3 TA0689A for 978 MHz) to the module's two inputs.

The [aircraft review](../docs/rev-e/aircraft.md) uses nominal 3.3 V device data. With matched ports, the [ADSBee m1421](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/#specs) upper 90% decoding endpoint of 0 dBm corresponds to −10.92 dBm at J3 for 978 MHz and −11.00 dBm for 1090 MHz. This is roughly 14 dB below estimated U46 compression. The safe maximum J3 input remains open.

Modeled loss before U46 is just 0.82 dB at 1030 MHz, 0.58 dB of it in FL4. FL4 is there for 1.7 GHz and up: a phone and this board's own Bluetooth otherwise mix in U46 onto 978 and 1090 MHz ([audit](../audit/REPORT.md)). Review strong wanted packets separately from pulsed blockers. Check mismatch, stability, overload recovery and possible damage at every stage before selecting gain or protection.

## Voice antenna

```mermaid
flowchart LR
    J2[SMA] --> D4[ESD part] --> F1[Filter 1] --> D5[Limiter] --> U4[LNA PSA4-5043+] --> F2[Filter 2] --> U5[Mixer ADL5350]
    U8[Si5351A, 139.4-158.4 MHz] --> P[6 dB pad] --> U5
    U5 --> A[Switched 30 dB pad] --> M1[Match up] --> FL1[21.4 MHz crystal filter] --> M2[Match down] --> U6[IF amplifier MAR-6SM+ and 6 dB pad] --> M3[Match] --> U7[Si4732]
```

| Item | Value |
|---|---|
| Oscillator | High side: channel + 21.4 MHz. About +4 dBm at the mixer after the pad. |
| IF filter | ECS-96SMF21A15, 15 kHz wide, 1.5 kohm ends |
| Crystal filter matches | 2.2 uH and 24 pF at each end: L14/C37 and L15/C38. ECS specifies 1500 ohm in parallel with 1.5 pF. The simulation gives 1600 ohm and 0.6 pF, before the board's own capacitance. |
| Match to the Si4732 | L12 1.8 uH and C24 24 pF, from 50 ohm to R13, 1.5 kohm |
| Limiter | D5, BAV99T, two diodes to ground in opposite directions after filter 1. L3 gives them a DC path. |
| Gain setting | Two PE4259 switches and a 30 dB pad after the mixer |
| Shield | Laird BMI-S-203 over the antenna filter, LNA, mixer, crystal filter and IF amplifier. The oscillator and Si4732 are outside. |
| Stack | PCBWay regular four-layer #1. Confirm pressed dielectric and finished copper before release |
| Antenna tracks | 0.25 mm, 0.30 mm nominal gap, 0.1855 mm above In1 with Dk 4.74 and 35 µm copper. Calculated 49.8 Ω before mask |

Run `python3 scripts/radio_budget.py` for the full budget. The limiter's loss is not in it. In short, for 10 dB signal-to-noise with 30 % AM:

| Case | High gain | Low gain |
|---|---|---|
| Typical | 0.59 uV | 8.2 uV |
| Every part poor | 0.95 uV | 23 uV |
| Every part poor, and the Si4732 6 dB worse at 21.4 MHz | 1.10 uV | 30 uV |

The goal is about 1 uV. The worst case misses it by 10 %.

A 5 W handheld on the same channel overloads the receiver from about 620 m at high gain and 40 m at low gain, in free space. 25 kHz off the channel, it is 78 m at high gain. A 5 W handheld 1 m away puts about +22 dBm into the antenna. The LNA's limit is +23 dBm for five minutes, hence D5.

Each bandpass filter in the simulation, with 2 % coils and 5 % capacitors:

| MHz | 100 | 118 | 127.5 | 137 | 160.8 | 179.8 |
|---|---|---|---|---|---|---|
| Loss, dB | 15 to 21 | 2.8 to 3.6 | 2.5 nominal | 2.6 to 3.8 | 15 to 21 | 26 to 31 |

## Please check

Aircraft and the whole board:

1. The amplifier with no band filter in front of it. The phone transmits up to about +23 dBm a few centimeters away, and cell bands lie on both sides of 978 MHz. Is a low-loss filter needed before the amplifier, at the cost of noise figure? Is a limiter needed?
2. The amplifier's stability, its 47 nH feed coil at 1 GHz, the ground vias at its two ground pins, and the splitter's values and layout.
3. The voice receiver next to the 3.3 V converter.
4. The ESP32-C5's antenna path: a 5 cm cable, socket J5, 11 mm of 50 ohm track, static protection D22 and connector J4. D22 is 0.4 pF, which we calculate costs about 0.1 dB at 2.4 GHz and 0.5 dB at 5.5 GHz. Is that acceptable? Can the antenna's 2.4 and 5 GHz signals overload either aviation receiver?
5. The In2 layer carries 3.3 V under the ADS-B module, with ground on In1 above it.
6. The amplifier and filters have no shield. Should they?

Voice:

7. **Limiter.** Does a pair of BAV99T diodes right after filter 1 protect the LNA enough? Do they add distortion near a transmitter?
8. **Oscillator leakage.** [Mini-Circuits p. 17](https://www.minicircuits.com/WebStore/dashboardPdf?model=PSA4-5043%2B#page=17) reports 28.25 dB typical U4 reverse isolation at 150 MHz, 3.3 V and 25 °C. Measure U5 leakage in this circuit, the reverse path through U4 and both filters, and coupling around them. See the [LO and image checks](../docs/rev-e/plan.md).
9. **Crystal filter first.** Is the filter's power limit, which ECS does not give, respected at high gain? Are 2.2 uH and 24 pF the right match on both sides on the real board?
10. **Image rejection.** Two filters give about 30 dB at 160.8 MHz with poor parts. Weather radio is at 162.4 to 162.55 MHz, and is heard on top of 119.6 to 119.75 MHz. Enough?
11. **Si4732 at 21.4 MHz.** Its AM sensitivity is specified at 520 kHz. The figure at 21.4 MHz is our assumption.
12. **LNA stability and match.** It sees a narrow filter on each side, so its load is far from 50 ohm outside the band. Does it need loading?
13. **FM broadcast.** One filter takes only about 8 dB off 108 MHz before the LNA. Is that enough near an FM transmitter?
14. **Mixer circuit.** The ADL5350 datasheet has a circuit for 136 to 176 MHz (figure 59) and one for lower frequencies. Ours is for 118 to 137 MHz, so L8, C15, L9, C16 and L10 are scaled and not measured.
15. **Known spurs.** 120.0 MHz from the ESP32-S3's 40 MHz crystal (the ESP32-C5's is 48 MHz), 135.0 MHz from the 27 MHz crystal, and harmonics of the 3.072 MHz audio clock across the band.
16. **Oscillator harmonics.** The Si5351A gives a square wave, with no low-pass filter before the mixer. In the simulation the two bandpass filters hold down what the mixer would hear around the second and third harmonic by at least 98 dB. Real layouts leak more. Is a filter needed?
17. **Strong signals.** The low-gain switch comes after the LNA and the mixer, so it does not protect them. The aircraft amplifier has no low-gain setting. Is either needed?
18. **Crystal filter footprint.** ECS does not give the height of the two middle pads. We used 2.0 mm.

## Measuring a prototype

Feed J2 from a signal generator and use a high-impedance probe. With -60 dBm at the antenna on the tuned channel, expect:

| Test point | After | Frequency | High gain | Low gain |
|---|---|---|---|---|
| TP1 | Filter 1 | Channel | -63 dBm | the same |
| TP2 | LNA | Channel | -39 dBm | the same |
| TP3 | Mixer | 21.4 MHz | -48 dBm | the same |
| TP4 | IF amplifier and pad | 21.4 MHz | -38 dBm | -68 dBm |
| TP5 | Radio regulator | DC | 3.3 V | 3.3 V |
| TP6, TP26 | Ground | | | |

Then measure the oscillator at J2 with a spectrum analyzer, with the receiver tuned to 118, 127.5 and 137 MHz. Use −57 dBm as a proposed screen pending confirmation of the [applicable measurement procedure](https://www.law.cornell.edu/cfr/text/47/15.111).

Sources: datasheets of the [PSA4-5043+](https://www.minicircuits.com/pdfs/PSA4-5043+.pdf), [TA0970A](https://www.lcsc.com/product-detail/C7115531.html) and [TA0689A](https://www.lcsc.com/product-detail/C50310813.html), [ADL5350, Rev. 0](https://www.analog.com/media/en/technical-documentation/data-sheets/ADL5350.pdf), [MAR-6SM+](https://www.minicircuits.com/pdfs/MAR-6SM+.pdf), [PE4259](https://www.psemi.com/pdf/datasheets/pe4259ds.pdf), [Si4732-A10](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/data-sheets/Si4732-A10.pdf), [AN332](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/application-notes/AN332.pdf), [Si5351](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/data-sheets/Si5351-B.pdf), [ECS-96SMF21A15](https://www.digikey.com/en/products/detail/ecs-inc/ECS-96SMF21A15/274089), [BMI-S-203-F](https://www.digikey.com/en/products/detail/laird-technologies-emi/BMI-S-203-F/2175890), [LP5907](https://www.ti.com/lit/ds/symlink/lp5907.pdf).
