# Aircraft receiver · J3 to U24

**Engineering decision** — keep the passive reference and Rev D in the comparison. Before committing to a fixed gain stage, find out how much weak-signal improvement it buys and how many strong messages it costs. A passive splitter followed by the existing SAWs and a full-gain amplifier on each branch would incur a substantial noise penalty while leaving the strong-signal limit at U24 almost unchanged.

All numbers below are calculations or published specifications. No Skywatch hardware was measured. No input level in this model establishes a safe test level.

## What the circuit actually does

The [Rev D connections](../../hardware/parts.json) put D21 across J3, then C60/L20/C61 ahead of the common U46 amplifier. C105 blocks its DC bias. The discrete splitter feeds FL2, C103 and U24 pin 26 at 1090 MHz and FL3, C104 and U24 pin 24 at 978 MHz. Both narrow filters follow U46.

| Check | Finding and consequence |
|---|---|
| 1030 MHz interference | The input network passes most of the energy to U46. The [MIT Lincoln Laboratory JFK survey, PDF page 36](https://www.ll.mit.edu/sites/default/files/publication/doc/2018-12/Panken_2012_ATC-390_WW-25379.pdf#page=36) motivates a pulsed blocking test. Select levels from the intended sites. |
| FL2 · 1090 MHz | [Tai-Saw TA0970A rev 3, pp. 2 and 5](https://datasheet.sic-components.com/TA0970A.pdf#page=2) specifies 2.3 dB typical and 3.0 dB maximum passband loss. The lower stopband guarantee ends at 970 MHz. **Neither 978 nor 1030 MHz has a guaranteed rejection figure in this sheet.** Obtain complex S-parameters and measure rejection at both frequencies. |
| FL3 · 978 MHz | [Tai-Saw TA0689A rev 4, pp. 2–3](https://datasheet.octopart.com/TA0689A-Tai-Saw-Technology-datasheet-187933045.pdf#page=2) specifies 3.0 dB typical and 3.5 dB maximum passband loss and at least 40 dB attenuation at 1030 and 1090 MHz under its test conditions. This helps U24 only while the shared stages remain linear. Both SAW drawings place input B and output E on the middle pads, corresponding to pins 2 and 5. Reconfirm current vendor revisions before release. |
| U46 bias | [Mini-Circuits PSA4-5043+, pp. 2–5](https://www.minicircuits.com/pdfs/PSA4-5043%2B.pdf#page=2) identifies RF input 3, output and DC feed 1, grounds 2 and 4. The schematic follows this topology. L35 connects output to U47's nominal 3.3 V rail. Its ideal 47 nH reactance is 289 Ω at 978 MHz and 322 Ω at 1090 MHz. [Murata's LQW18AN47NG00D sheet](https://datasheet.octopart.com/LQW18AN47NG00D-Murata-datasheet-67271399.pdf#page=1) gives 2.6 GHz minimum self-resonance. Verify the mounted choke, bypass network and ground inductance over the full stability sweep. |
| U24 integration | [ADSBee m1421 guidance](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/#rf-and-layout) confirms both input assignments, 50 Ω feeds and a passive carrier reference. Check top copper keepouts and filled, capped thermal vias with the assembler. Measure the filtered rail at pins 1, 4, 19 and 22 during startup and load changes against the 1.8–3.3 V operating range. |

## Quantitative comparison

The [calculation](../../scripts/aircraft_review.py) reads values and checks RF connections before solving the matched networks. It uses the [project's lumped loss estimates](../../scripts/simulate.py), plus [D21 capacitance](https://assets.nexperia.com/documents/data-sheet/PESD5V0F1BL.pdf#page=4) specified at **1 MHz**. The sampled range covers the eight combinations of C60/C61 ±0.25 pF and L20 ±2%, each with 0.40 or 0.55 pF for D21. This is a sensitivity study. It gives no production tolerance guarantee at GHz frequencies.

| Frequency | J3 to U46 nominal loss | Sampled loss |
|---|---:|---:|
| 900 MHz | 0.959 dB | 0.640–1.573 dB |
| 978 MHz | 0.406 dB | 0.276–0.695 dB |
| 1030 MHz | 0.235 dB | 0.174–0.439 dB |
| 1090 MHz | 0.151 dB | 0.125–0.317 dB |

At 1030 MHz, the earlier ideal three-element result was 0.121 dB. Adding estimated losses, parasitics and D21 raises it to 0.235 dB, so about 95% of the available power still reaches a matched input.

For a passive reference, model D21 and a [Mini-Circuits SCN-2-11+](https://www.minicircuits.com/pdfs/SCN-2-11%2B.pdf#page=1) with 3.0 dB division and 0.5 dB typical excess loss, based on the [manufacturer's carrier design](https://pantsforbirds.com/wp-content/uploads/2026/06/adsbee_1421-A.zip). For the third comparison, follow that splitter with the respective SAW, a separate amplifier on each branch and the output coupling capacitor. This last case uses ideal bias and matched interfaces. A low-loss diplexer would need its own data.

| Band | Architecture | Gain to U24 | Front-end noise figure | J3 level corresponding to 0 dBm at U24 |
|---|---|---:|---:|---:|
| 978 | Passive | −3.52 dB | 3.52 dB | +3.52 dBm |
| 978 | Rev D | +10.92 dB | 1.34 dB | −10.92 dBm |
| 978 | SAW before per-band gain | +10.97 dB | 7.25 dB | −10.97 dBm |
| 1090 | Passive | −3.52 dB | 3.52 dB | +3.52 dBm |
| 1090 | Rev D | +11.79 dB | 1.05 dB | −11.79 dBm |
| 1090 | SAW before per-band gain | +11.67 dB | 6.55 dB | −11.67 dBm |

The [m1421 specifications](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/#specs) list 0 dBm as the upper end of a **90% decode range**. Damage and hard clipping thresholds remain unknown. Use module packet counts and calibrated input levels. [Skywatch currently requests CSBEE aircraft reports](../../firmware/core/adsbee.cpp), which aggregate messages.

For each active path the noise factor is `Lpre × (Famp + (Lpost − 1) / Gamp)` with losses and gain as linear power ratios at reference temperature. This excludes U24. A gain increase of 11 dB cannot establish an 11 dB sensitivity improvement. The 3 V, 1 GHz typical amplifier data give 17.5 dB gain, 0.73 dB noise figure and +17.4 dBm output at 1 dB compression. Estimated input compression is +0.9 dBm, about +1.1 dBm at J3 for 1030 MHz. Actual 3.3 V pulsed operation, compression recovery, supply coupling, thermal behavior and stability still need verification.

The model treats the SAWs as matched in-band losses. As a stress check, sweeping a reflection magnitude of 0.99 through 360 phases at the other branch gives 2.71–3.61 dB loss from U46 output to FL3 input and 2.58–3.89 dB to FL2. These are illustrative loads. Include the [actual branch lengths](../rf-audit/after/nets.csv), 6.725 and 11.887 mm respectively, and measured filter and amplifier S-parameters in the next model.

## Review before changing the circuit

1. Compare passive and powered fixtures at the same calibrated J3 plane. Check weak and strong endpoints separately at 90% and 95% decode on both bands with matching firmware and message types.
2. In a shielded, conducted fixture, compare weak packets during a strong opposite-band input, pulsed 1030 interference and nearby cellular traffic. Check recovery, false reports and stability. Verify component and instrument limits before applying any signal.
3. If the module runs out of strong-signal margin first, compare lower or switchable gain. If U46 compresses first, investigate low-loss selection ahead of it. Keep the [J3 side-ground and U46 return corrections](../rf-audit/feedback/README.md) in every layout candidate.

Run `python3 scripts/aircraft_review.py` and `uv run pytest tests/test_aircraft_review.py`. With ngspice installed, add `--ngspice` to the script. The ngspice 39 cross-check agrees within 0.00001 dB for six frequencies at matched ports and with a 1 kΩ load on the other splitter arm. This checks the passive equations against the same lumped assumptions.
