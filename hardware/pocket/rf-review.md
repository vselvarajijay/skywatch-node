# RF review pack, pocket receiver Rev B

**Do not order: RF review pending.** No RF engineer has seen this board, nothing has been built, and every number is calculated.

The voice receiver is the same circuit and copper as on the USB radio board, turned a quarter turn. Its signal path, budget and questions are in that board's [review pack](../radio-board/rf-review.md). This page lists only what is different here.

## Aircraft antenna

J3, static protection D21, a high-pass filter (C60 2.7 pF, L20 6.8 nH, C61 2.7 pF), amplifier U46 (PSA4-5043+ at 3.3 V, fed through L35 47 nH), a two-way splitter made of single parts (C100 4.3 pF, L30 and L31 11 nH, C101 and C102 2.2 pF, R101 100 ohm), then one SAW filter per band (FL2 TA0970A for 1090 MHz, FL3 TA0689A for 978 MHz) to the module's two inputs.

| Datasheet figure | 978 MHz | 1090 MHz |
|---|---|---|
| Amplifier at 3 V and 1 GHz: gain, noise figure | 17.5 dB, 0.73 dB | same |
| SAW filter loss, typical and most | 3 dB, 3.5 dB | 2.3 dB, 3 dB |

High-pass filter and splitter together lose 3.6 dB at 978 MHz and 3.5 dB at 1090 MHz, calculated with ideal capacitors, inductor Q of 50 and 50 ohm ends. That was with the two next to each other. Now the amplifier sits between them, and its input match is only about 10.6 dB.

Net gain from antenna to module: about 11 dB. The module accepts up to 0 dBm, so it would overload from about -11 dBm at the antenna.

The amplifier's output compresses by 1 dB at +17.4 dBm, which is about +1 dBm at its input. Its limit is +17 dBm continuous. Only the high-pass filter stands before it, so nearby phones and cell towers reach it.

## Please check

1. The amplifier with no band filter in front of it. The phone transmits up to about +23 dBm a few centimeters away, and cell bands lie on both sides of 978 MHz. Is a low-loss filter needed before the amplifier, at the cost of noise figure? Is a limiter needed?
2. The amplifier's stability, its 47 nH feed coil at 1 GHz, the ground vias at its two ground pins, and the splitter's values and layout.
3. The voice receiver next to the 3.3 V converter. Rev A's charger and 5 V converter are gone.
4. The ESP32-C5's antenna is now outside, on a cable. Can its 2.4 and 5 GHz signals overload either aviation receiver?
5. The In2 layer carries 3.3 V under the ADS-B module, with ground on In1 above it.
6. The amplifier and filters have no shield. Should they?

Sources: datasheets of the [PSA4-5043+](https://www.minicircuits.com/pdfs/PSA4-5043+.pdf), [TA0970A](https://www.lcsc.com/product-detail/C7115531.html) and [TA0689A](https://www.lcsc.com/product-detail/C50310813.html).
