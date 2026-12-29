# Aircraft receiver · J3 to U24

**Decision pending · T02 and T03.** Test the passive carrier and a lower or bypassable gain path alongside Rev D. Its shared gain brings the module to the upper end of its published decode range roughly 14 dB before estimated U46 compression on either wanted band. At 1030 MHz the shared amplifier has very little protection. These are two different problems. Hold LNA, limiter and filter selection until both are characterized.

**No safe maximum at J3 has been established.** All figures here are vendor specifications or estimates. No Skywatch hardware was measured. Never use these calculations as test setpoints.

## J3 through the first amplifier

Checked against the [KiCad schematic](../../hardware/skywatch_receiver.kicad_sch), its [PDF](../images/schematic.pdf) and the [parts list](../../hardware/parts-list.csv). The pin numbers below refer to Skywatch.

| Part | Manufacturer and order code | Connection |
|---|---|---|
| J3 | Samtec `SMA-J-P-H-ST-EM1` | Center pin 1 to `ANT2`, shell to GND |
| D21 | Nexperia `PESD5V0F1BL,315` | Shunt from `ANT2` to GND for ESD |
| FL4 | Mini-Circuits `LFCN-1200+` | [LFCN-1200+](https://www.minicircuits.com/pdfs/LFCN-1200%2B.pdf) low-pass from `ANT2` (pin 1) to `ANT2_LPF` (pin 3), 2 and 4 GND |
| C60 | Fenghua `0603CG2R7C500NT` | Series 2.7 pF from `ANT2_LPF` to `HPF_MID` |
| L20 | Murata `LQW18AN6N8C00D` | Shunt 6.8 nH from `HPF_MID` to GND |
| C61 | Fenghua `0603CG2R7C500NT` | Series 2.7 pF from `HPF_MID` to `AMP_IN` |
| U46 | Mini-Circuits `PSA4-5043+` | Pin 3 input, 1 output and DC feed `AMP_OUT`, 2 and 4 GND |
| U47 and L35 | TI `LP5907MFX-3.3/NOPB`, Murata `LQW18AN47NG00D` | Nominal 3.3 V via 47 nH to U46.1. C106 1 nF and C107 1 µF on `3V3_AMP` |

C105 (100 pF) blocks DC. The splitter uses L30/L31 (11 nH), C100 (4.3 pF), C101/C102 (2.2 pF) and R101 (100 Ω). Both narrow filters come after U46.

- **1090 MHz** · `SPLIT_A` → FL2 TA0970A → C103 (100 pF) → `ADSB_RF` → U24 ADSBee m1421 pin 26.
- **978 MHz** · `SPLIT_B` → FL3 TA0689A → C104 (100 pF) → `UAT_RF` → U24 pin 24.

## Device limits and unanswered questions

| Check | Finding and consequence |
|---|---|
| 1030 MHz interference | The input network passes most of the energy to U46. The [MIT Lincoln Laboratory JFK survey, PDF page 36](https://www.ll.mit.edu/sites/default/files/publication/doc/2018-12/Panken_2012_ATC-390_WW-25379.pdf#page=36) motivates a pulsed blocking test. Select levels from the intended sites. |
| FL2 · 1090 MHz | [Tai-Saw TA0970A rev 3, pp. 2 and 5](https://www.rfmw.com/datasheets/taisaw/ta0970a%20_rev.3.0_.pdf#page=2) specifies 2.3 dB typical and 3.0 dB maximum passband loss. The lower stopband guarantee ends at 970 MHz. **Neither 978 nor 1030 MHz has a guaranteed rejection figure in this sheet.** Obtain complex S-parameters and measure rejection at both frequencies. |
| FL3 · 978 MHz | [Tai-Saw TA0689A rev 4, pp. 2–3](https://datasheet.octopart.com/TA0689A-Tai-Saw-Technology-datasheet-187933045.pdf#page=2) specifies 3.0 dB typical and 3.5 dB maximum passband loss and at least 40 dB attenuation at 1030 and 1090 MHz under its test conditions. This helps U24 only while the shared stages remain linear. Both SAW drawings place input B and output E on the middle pads, corresponding to pins 2 and 5. Reconfirm current vendor revisions before release. |
| U46 bias | [Mini-Circuits PSA4-5043+, pp. 2–5](https://www.minicircuits.com/WebStore/dashboardPdf?model=PSA4-5043%2B#page=2) identifies RF input 3, output and DC feed 1, grounds 2 and 4. The schematic follows this topology. L35 connects output to U47's nominal 3.3 V rail. Its ideal 47 nH reactance is 289 Ω at 978 MHz and 322 Ω at 1090 MHz. [Murata's LQW18AN47NG00D sheet](https://datasheet.octopart.com/LQW18AN47NG00D-Murata-datasheet-67271399.pdf#page=1) gives 2.6 GHz minimum self-resonance. Verify the mounted choke, bypass network and ground inductance over the full stability sweep. |
| U24 integration | [ADSBee m1421 guidance](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/#rf-and-layout) confirms both input assignments, 50 Ω feeds and a passive carrier reference. Check top copper keepouts and filled, capped thermal vias with the assembler. Measure the filtered rail at pins 1, 4, 19 and 22 during startup and load changes against the 1.8–3.3 V operating range. |

## Quantitative comparison

The [calculation](../../scripts/aircraft_review.py) reads values and checks RF connections before solving the matched networks. It uses the [project's lumped loss estimates](../../scripts/simulate.py), plus [D21 capacitance](https://assets.nexperia.com/documents/data-sheet/PESD5V0F1BL.pdf#page=4) specified at **1 MHz**. The sampled range covers the eight combinations of [C60/C61 ±0.25 pF](https://item.szlcsc.com/96381.html) and [L20 ±0.2 nH](https://pim.murata.com/asset/pim4/inductor/JELF243A-0024_PDF_INDUCTOR?lastModifiedDatetime=20250708072041) (2.94%), each with 0.40 or 0.55 pF for D21. This is a sensitivity study. It gives no production tolerance guarantee at GHz frequencies.

| Frequency | High-pass and D21, nominal | High-pass and D21, sampled | FL4, typical | J3 to U46, nominal |
|---|---:|---:|---:|---:|
| 900 MHz | 0.959 dB | 0.601–1.655 dB | 0.470 dB | 1.429 dB |
| 978 MHz | 0.406 dB | 0.258–0.744 dB | 0.538 dB | 0.943 dB |
| 1030 MHz | 0.235 dB | 0.166–0.461 dB | 0.583 dB | 0.817 dB |
| 1090 MHz | 0.151 dB | 0.123–0.327 dB | 0.635 dB | 0.785 dB |

FL4 is a matched loss read between points of the vendor's typical table. Its limit is 1 dB up to 1200 MHz. It adds about its own loss to the noise figure. In return it takes 1.7 GHz phones and 2.4 GHz Bluetooth out of U46.

At 1030 MHz, the earlier ideal three-element result was 0.121 dB. Adding estimated losses, parasitics and D21 raises it to 0.235 dB. With FL4 it is 0.817 dB, so about 83% of the available power still reaches a matched input.

For a passive reference, model D21 and a [Mini-Circuits SCN-2-11+](https://www.minicircuits.com/pdfs/SCN-2-11%2B.pdf#page=1) with 3.0 dB division and 0.5 dB typical excess loss, based on the [manufacturer's carrier design](https://pantsforbirds.com/wp-content/uploads/2026/06/adsbee_1421-A.zip). For the third comparison, follow that splitter with the respective SAW, a separate amplifier on each branch and the output coupling capacitor. This last case uses ideal bias and matched interfaces. A low-loss diplexer would need its own data.

| Band | Architecture | Gain to U24 | Front-end noise figure | J3 level corresponding to 0 dBm at U24 |
|---|---|---:|---:|---:|
| 978 | Passive | −3.52 dB | 3.52 dB | +3.52 dBm |
| 978 | Rev D | +10.92 dB | 1.81 dB | −10.92 dBm |
| 978 | SAW before per-band gain | +11.51 dB | 7.20 dB | −11.51 dBm |
| 1090 | Passive | −3.52 dB | 3.52 dB | +3.52 dBm |
| 1090 | Rev D | +11.00 dB | 1.69 dB | −11.00 dBm |
| 1090 | SAW before per-band gain | +11.51 dB | 6.56 dB | −11.51 dBm |

The [m1421 specifications](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/#specs) give **90% message decoding** from −89 to 0 dBm for Mode S and −94 to 0 dBm for UAT at the module. The upper endpoint says nothing about damage, blocker rejection or the onset of hard clipping. Do not extrapolate the weak thresholds by subtracting front-end gain. U24's own noise contribution is unknown. For the active paths the modeled front-end noise factor is `Lpre × (Famp + (Lpost − 1) / Gamp)` with linear power ratios at reference temperature.

The [complex amplifier model and gain trials](rf-model.md) add reflection sensitivity, stability checks and the noise cost of a lower gain path.

## How much headroom is there?

Use [Mini-Circuits expanded data, pp. 17, 20 and 23](https://www.minicircuits.com/WebStore/dashboardPdf?model=PSA4-5043%2B#page=17) at **3.3 V at U46**. Interpolate gain, noise figure and output P1dB in dB between adjacent samples at 950, 1000 and 1200 MHz. This supersedes the single 3 V approximation. Check actual bias after L35, including regulator tolerance, DC drop, startup, ripple and load. Temperatures below select typical U46 data only. The passives remain nominal.

At 1 dB compression, gain has fallen by 1 dB. Thus `J3 at P1dB = output P1dB − small-signal gain + 1 + input loss`. At that point, each matched SAW input sees output P1dB less the modeled loss through the bias, coupling and splitter network. These are single-tone estimates. The blocker has no in-band decode endpoint.

| MHz | U46 gain at 25 °C | J3 for U24 upper endpoint | J3 at U46 P1dB, −45 / 25 / 85 °C | Each SAW input at U46 P1dB, 25 °C |
|---|---:|---:|---:|---:|
| 978 | 18.04 dB | −10.92 dBm | +3.08 / +2.87 / +2.41 dBm | +15.80 dBm |
| 1030 | 17.71 dB | — | +3.36 / +3.16 / +2.71 dBm | +15.88 dBm |
| 1090 | 17.34 dB | −11.00 dBm | +3.72 / +3.53 / +3.11 dBm | +15.84 dBm |

- **Wanted signals.** The estimated separations are 13.8 dB at 978 and 14.5 dB at 1090. These are differences between two reference levels, not available safety margins. A post-amplifier pad could move the module endpoint, but leaves U46 exposed. A limiter sized solely to prevent damage could still allow severe packet loss.
- **Blockers.** At the 1030 MHz compression example the FL3 data above imply at most about −24.1 dBm at its output under matched test conditions. There is no equivalent FL2 bound. Neither value predicts pulsed desensitization. Compare selection before U46 if blocking appears there. The SAW-first example sacrifices noise performance and still delivers considerable wanted-band gain.
- **Survival.** [U46 p. 3](https://www.minicircuits.com/WebStore/dashboardPdf?model=PSA4-5043%2B#page=3) gives absolute maximum CW inputs of +17 dBm continuous and +23 dBm for at most five minutes. Both SAWs list +20 dBm maximum RF input with DC limits of 0 V (FL2) and 3 V (FL3). Preserve C105. At the sampled U46 compression points the largest matched SAW estimate is +16.41 dBm. There is no guaranteed margin for pulses, mismatch, overdrive or production spread. D21 has no specified RF limiting threshold.
- **Stability.** The 25 °C table shows K below one at 50–70 MHz. This warrants checking source and load stability outside the wanted bands, including bias networks and supply ramp. It does not demonstrate oscillation.

The model treats the SAWs as matched in-band losses. As a stress check, sweeping a reflection magnitude of 0.99 through 360 phases at the other branch gives 2.71–3.61 dB loss from U46 output to FL3 input and 2.58–3.89 dB to FL2. These are illustrative loads. Include the [actual branch lengths](../rf-audit/after/nets.csv), 6.725 and 11.887 mm respectively, and measured filter and amplifier S-parameters in the next model.

## Review before changing the circuit

1. **Set the input envelope before any high-level test.** Ask the module vendor for recommended and absolute maximum CW, pulse peak, width, duty, recovery and opposite-band blocking limits at pins 24 and 26, powered and unpowered. Obtain applicable pulse ratings for the SAWs, U46 and protection. Specify simultaneous worst-site inputs at J3 including feeder, external gain and nearby transmitters. For each device, refer its allowable power back through the maximum preceding gain and minimum loss, including mismatch, uncertainty and margin. Use the lowest bound and verify total and peak waveform power. Do not credit compression or the ESD diode as protection. Missing data keeps the test on hold.
2. Compare the passive carrier, shared gain and a lower or bypassable gain fixture. Calibrate at the module ports and J3 separately. Record firmware, configured gain, preamble mode, frame type, transmitted counts, valid counts, false reports and confidence intervals at 90% and 95%. [Default Mode S RSSI can saturate near −53 dBm](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/). [Skywatch requests aggregated CSBEE reports](../../firmware/core/adsbee.cpp). Use raw packet records and calibrated levels.
3. In a shielded conducted fixture with approved limits, hold a weak wanted waveform on one band. Add the other band, pulsed 1030 MHz and representative cellular blockers individually, then together. Swap bands. Record gain at U46 and valid-packet loss and recovery at U24. Compare against an independent passive receiver. Preserve [J3 ground returns](../rf-audit/feedback/README.md) on all candidates.

Run `python3 scripts/aircraft_review.py` and `uv run pytest tests/test_aircraft_review.py`. With ngspice installed, add `--ngspice` to the script. The ngspice 39 cross-check agrees within 0.00001 dB for six frequencies at matched ports and with a 1 kΩ load on the other splitter arm. This checks the passive equations against the same lumped assumptions.
