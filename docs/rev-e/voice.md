# Voice receiver · Rev D evidence for Rev E

**Hold the component and placement decisions.** The final 21.4 MHz input load and the driven mixer response could both change the gain budget. The switch rail needs an operating-limit check before prototype approval. No physical receiver measurements are available.

## 1. Check the switch supply before applying power

[U9 and U10](../../hardware/parts.json) share R25 (4.7 kΩ) and C35 (100 nF) on `SW_VDD`. The [PE4259 data sheet, Tables 2 and 5](https://psemi.com/pdf/datasheets/pe4259ds.pdf#page=2) gives a recommended 1.8 to 3.3 V supply, with 9 µA typical and 20 µA maximum per switch under its specified test condition. It specifies no minimum current. A high control level selects RF1, matching the firmware’s low-gain selection through R24, R23 and R22. Low selects RF2 through `ATT_THRU`.

The [LP5907 output tolerance](https://www.ti.com/lit/ds/symlink/lp5907.pdf#page=5) allows 3.366 V at the high end under the stated conditions. Dropping 66 mV across a nominal R25 would require at least 14.0 µA **combined**. Two typical currents would clear that threshold, but a guaranteed minimum is missing. This leaves the maximum voltage unresolved. Check both control states, rail startup, reset and power-down. Also check CTRL against VDD during sequencing. The [switch comparison](switch.md) includes R25 tolerance, CTRL loading and shutdown timing. A shunt alone can reduce the allowed CTRL voltage too far. Retain the existing circuit pending review.

## 2. Validate the final match and audio chain first

[U7’s product brief](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/data-shorts/Si4732-A10-short.pdf) includes 21.4 MHz in its shortwave range. It does not establish sensitivity there. The [tuning code](../../firmware/main/main/radio.cpp) selects AM, a 32.768 kHz external reference and 21,400 kHz with ANTCAP = 1, matching [AN332, page 79](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/application-notes/AN332.pdf#page=79). The programmed capacitance estimate is 7.095 pF. The powered input impedance still needs measurement.

The existing [simulator](../../scripts/simulate.py) checks both FL1 terminations. The [new model](../../scripts/voice_review.py) starts farther downstream at IF2, after the amplifier and pad. It includes L12, the parallel combination of C24, L13 and R13 at `IF_HI`, coupling capacitor C25 and the AMI load. The [routing inventory](../rf-audit/after/nets.csv) shows 7.740 mm on `IF_HI` and 2.347 mm on `AMI`. Include both in the capacitance extraction.

| Illustrative AMI resistance | Extra capacitance at IF_HI | Nominal voltage deficit | 32 signed tolerance combinations |
|---|---:|---:|---:|
| Open | 0 pF | 1.52 dB | 0.97–2.47 dB |
| Open | 1 pF | 1.31 dB | 0.93–2.17 dB |
| 7 kΩ | 1 pF | 2.00 dB | 1.71–2.73 dB |
| 7 kΩ | 5 pF | 1.74 dB | 1.70–2.18 dB |

The reference is an ideal voltage step-up from a 50 Ω source to 1.5 kΩ. The resistance and stray capacitance are sensitivity trials. The 7 kΩ case tests the order of magnitude raised in [an Si4732 input review](https://github.com/esp32-si4732/ats-mini/discussions/303) on different hardware. At 1 pF added, this model gives 79 − j31 Ω at IF2 for the 7 kΩ trial. Even changing the probe capacitance could shift the apparent match. The [budget](../../scripts/radio_budget.py) assumes 1.2 dB typical and 2.2 dB poor per matching network. The voltage deficit can exceed those allowances. It cannot be substituted directly for the cascaded noise figure.

**Next experiment.** Use a calibrated low-loading fixture, compare input admittance in the intended powered mode, and measure 30% AM tone recovery through this network. Test U7 alone, then IF2 through U7, then J2 end to end. Hold gain, squelch and AGC conditions constant. Property 0x3102 selects [6 kHz](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/application-notes/AN332.pdf#page=94), followed by a [3.4 kHz digital low-pass](../../firmware/core/audio.cpp) and ADPCM. Specify the proposed 3 kHz noise bandwidth separately on the analyzer. Keep raw digital audio and phone audio results separate.

## 3. Test the shared mixer node and oscillator together

[ADL5350 Table 6](https://www.analog.com/media/en/technical-documentation/data-sheets/adl5350.pdf#page=6) connects pins 1 and 8 **inside U5**. Preserve `MIX_RF` and `MIX_IF` as separate PCB nets. [Figure 59](https://www.analog.com/media/en/technical-documentation/data-sheets/adl5350.pdf#page=19) uses 136–176 MHz RF and 45 MHz IF. [ADI’s discussion of a 21.4 MHz IF](https://ez.analog.com/rf/f/q-a/73549/adl5350-frequency-range) stresses the external networks. On Rev D, L8/C15 are series tuned and L9/C16 are a parallel trap followed by C17.

Drive the internal node at a single frequency in the passive model and terminate each external branch in 50 Ω. The ratio of power delivered to the intended load versus the other load is 20 log₁₀ of the opposite branch impedance magnitude divided by the intended branch impedance magnitude.

| Frequency | Favored branch | Nominal preference | 32 tolerance endpoints |
|---|---|---:|---:|
| 21.4 MHz | IF | 12.90 dB | 12.48–13.35 dB |
| 118 MHz | RF | 13.82 dB | 10.87–18.28 dB |
| 127.5 MHz | RF | 27.82 dB | 19.97–25.04 dB |
| 137 MHz | RF | 14.45 dB | 11.13–19.99 dB |

Endpoint samples can miss an interior resonance. The metric compares external branches only. Actual BPF2, switch and crystal filter terminations vary with frequency. Measure conversion loss, image rejection and LO leakage under real drive at both edges as well as midband. Test strong signals before the pad because it follows U4 and U5.

The [clock planner](../../firmware/core/si5351.cpp) switches from divide-by-six to divide-by-four above 150 MHz, consistent with [AN619 §4.1.3](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/application-notes/AN619.pdf#page=5). Check lock and audio recovery through 128.600 MHz voice tuning in both directions. With 50 Ω ends, C30, R19–R21 and C31 give about 6.15 dB loss at 139.4, 150 and 158.4 MHz. The [Si5351 output impedance](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/data-sheets/Si5351-B.pdf#page=8) is typical. The passive result cannot establish the assumed +4 dBm drive or spectral purity.

At 118.300 and 134.300 MHz voice tuning, 7 × (voice + 21.4 MHz) gives 977.900 and 1089.900 MHz. A 25 kHz tuning change moves that candidate product 175 kHz. Compare fixed weak aircraft inputs as the oscillator moves. Radio-off also gates U7’s reference and resets U7. Use a controlled tuning sweep to identify any moving product. Test the high-side images at voice + 42.8 MHz independently.

## Reproduce the checks

Run `python3 scripts/voice_review.py` and `uv run pytest -q tests/test_voice_review.py`. The Python model reads the design values and verifies the modeled connections. Its [tests](../../tests/test_voice_review.py) include reference results from independent ngspice AC circuits. The analytical results agreed within 0.00001 dB at 15 tested points. This checks the calculation only.

- TDK gives [L12](https://product.tdk.com/en/system/files/dam/doc/product/inductor/inductor/smd/catalog/inductor_automotive_standard_mlf1608_en.pdf#page=2) ±5% and [L13](https://product.tdk.com/en/search/inductor/inductor/smd/info?part_no=MLF1608E6R8KTA00) ±10%. Estimate coil parallel capacitance from nominal inductance and typical self-resonance at 130 and 60 MHz. Repeat at the stated minima of 90 and 40 MHz. Sweep Q of 15, 30 and 60 as assumptions at 21.4 MHz.
- Use the project’s loss and tolerance assumptions for the remaining passives. Treat Q, high-frequency capacitor behavior, actual copper, shields and chip loading as unresolved. These are point checks and endpoint trials. They provide no yield guarantee.
