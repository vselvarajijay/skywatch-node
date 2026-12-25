# RF review pack, pocket receiver Rev A

**Do not order: RF review pending.** No RF engineer has seen this board, nothing has been built, and every number is calculated.

The voice receiver is the same circuit and copper as on the USB radio board, turned a quarter turn. Its signal path, budget and questions are in that board's [review pack](../radio-board/rf-review.md). This page lists only what is different here.

## Aircraft antenna

J3, static protection D21, a high-pass filter (C60 2.7 pF, L20 6.8 nH, C61 2.7 pF), then a two-way splitter made of single parts (C100 4.3 pF, L30 and L31 11 nH, C101 and C102 2.2 pF, R101 100 ohm) to the module's 978 MHz and 1090 MHz inputs.

| | 127 MHz | 978 MHz | 1090 MHz | 2450 MHz |
|---|---|---|---|---|
| Loss to each input | 58 dB | 3.6 dB | 3.5 dB | 20 dB |
| Match at the antenna | -0.0 dB | -14.2 dB | -17.0 dB | -0.2 dB |

Calculated with ideal capacitors, inductor Q of 50 and 50 ohm inputs. The static protection part and the tracks are not included.

## Please check

1. The splitter: values, layout, and whether the 3 dB is acceptable without an amplifier in front of it. Would you separate the two bands by filters instead?
2. The voice receiver next to the battery charger, the 5 V converter and the 3.3 V converter. The charger is about 10 mm from the voice receiver's clock and Si4732.
3. The ESP32-C5's antenna is on the top edge, between the two antenna connectors. Can its 2.4 and 5 GHz signals overload either aviation receiver?
4. The In2 layer carries 3.3 V under the ADS-B module, with ground on In1 above it.
5. The magnetic charging module works a few millimetres from the board, and the phone lies behind it. What should be shielded?
