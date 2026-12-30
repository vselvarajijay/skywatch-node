# Skywatch · Ground returns and isolation

*Part of the [six-layer study](README.md) from December 26, 2026. Not a current board.*

**Keep the two dedicated references for the next layout study.** On the same 64 × 88 mm outline, back signal length without adjacent ground fell from 301.69 to 4.56 mm. The west edge beside U40 remains open for 19.4 mm. This computational review measures saved copper geometry. Independent engineering review, RF measurements and release approval remain open.

![Ground vias and back signals over adjacent ground on the four-layer control and six-layer trial](isolation-comparison.svg)

The [four-layer control](../../hardware/skywatch_receiver.kicad_pcb) already includes the [J3 and J5 changes](../rev-d/returns.md). The [trial](../../scripts/six_layer.py) changes stack, pours, stitching and local routes together. This comparison cannot attribute the entire improvement to layer count.

## What changed

| Check | Control | Trial |
|---|---:|---:|
| GND through vias centered in both main reference fills | 357 of 408 | 575 of 575 |
| Grid distance to nearest GND via, median / 95th / maximum, mm | 2.01 / 5.95 / 10.11 | 1.42 / 2.77 / 6.48 |
| Longest via-to-ground distance at a non-ground via, both main fills, mm | 12.47 at ADSB_TXD | 3.61 at C5_RXD |
| Back signal centerline outside adjacent GND, mm | 301.689 of 665.684 | 4.560 of 666.204 |
| Back C5_RXD / C5_TXD outside GND, mm | 51.930 / 42.437 | 0 / 0.580 |
| Back supply centerline outside GND, mm | 13.492 | 0.401 |

Each trial reference, In1 and In4, has one connected GND fill covering 93.01% of gross area. In2 and In3 carry the main supplies. Total poured area in stack order is 62.31%, 93.01%, 91.17%, 91.91%, 93.01% and 82.34%, before adding traces and pads or subtracting drills. Confirm actual residual copper and press with the fabricator. Each modeled ground region has a through tie. Via count alone cannot bound return inductance.

**Sensitive paths.** The three feeds, 41.59 mm of aircraft routing and 82.80 mm of USB data copper have adjacent ground across their track widths and signal lands on both boards. USB remains on F.Cu over In1 at 0.197 mm width. The total includes both polarities and connector branches. Walking the actual paths through U20 gives 40.875 mm each in orientation A and 38.019 mm each in B, excluding resistor bodies. Check the U20 discontinuity electrically. Trial voice RF/IF and oscillator traces total 139.22 and 48.19 mm respectively. Their widths project onto ground outside their own via clearances, including the revised 0.186 mm IF1, ATT_OUT and IF2 traces. The two ATT_OUT transitions have main GND ties within 1.01 mm and the two CLK_32K transitions within 0.86 mm. Some lands still extend over clearances, especially U10.1 on ATT_OUT (0.105 of 0.521 mm²). Inspect these transitions with the switch and LO returns.

## Remaining priorities

1. **J3 and U41.** ANT2 and C5_EN parallel for 7.32 mm at x 108.20 and 110.35, y 104.23–111.55. Their trace gap rises from 1.945 to 1.977 mm. At the pads the trial narrows to 0.857 mm from C5_EN and 0.682 mm from +3V3. Evaluate reset edges and rail noise separately at the first amplifier. The LO_IN and MIX_RF lands approach to 0.75 mm at U5. Include the [LO harmonic crossings](../rev-d/plan.md#leakage-image-rejection-and-outdoor-ports) in simultaneous 978/1090 MHz sensitivity tests.
2. **Perimeter and launches.** The longest west span is x 100, y 161.6–181. The farthest sample is (100.125, 168.125). Evaluate a wider margin beside U40 if edge leakage warrants it. Keep its antenna volume clear. Using the [wavelength screen](../rf-audit/feedback/evidence.md) at 5745 MHz with homogeneous Dk 4.45 gives 2.47 mm for λ/10. Of 116 projected spans, 41 exceed it. This is an illustrative check. Establish actual modes, active transmitters and harmonics before adopting a pitch. U40 and J5 exclusion rectangles show zero overlap on all six layers. Both U24 top exclusions are clear. Check the housing and J5 jumper in assembly.
3. **Remaining interruptions.** Review C5_EN around (111.1, 151.3), ADSB_TXD near (113.2, 157.2), SW_VDD near (145.26, 121.48) and the C5_RXD transition at (114.3, 160). The longest remaining single back centerline interruption is 0.418 mm. Front signals retain 2.726 mm total, including CC, reset, LED and gain control. Audio centerlines clear, with less than 0.002 mm² total track-edge exposure.
4. **Parallel traces.** The highest trial overlap/gap ratio outside USB pairings is CC1_SENSE to CC2_SENSE, 21.2 mm at 0.8 mm. Prioritize active edges. B.Cu I2S_BCLK to I2S_DIN now overlaps 8.30 mm at 0.35 mm gap, previously 8.10 at 0.25. DIN to FS opens from 0.20 to 0.33 mm. CLK_32K to BCLK opens from 0.50 to 0.59 mm while overlap increases from 2.25 to 2.84 mm. Rank actual coupling by measured spectra, terminations and receiver margin.

| F.Cu feed over In1 | Length, control → trial, mm | Largest side tie gap, mm | Trial samples missing side ground |
|---|---:|---:|---:|
| J3 · ANT2 | 21.695 → 21.695 | 4.21 → 4.21 | 1 / 381 |
| J4 · ANT3 | 11.327 → 11.044 | 5.75 → 2.90 | 4 / 163 |
| J2 · ANT | 17.124 → 17.124 | 4.93 → 4.93 | 1 / 248 |

Feed widths change from 0.250 to 0.186 mm. J4's four misses cluster at the bend near (131.93, 97.27). Check connector, clamp, socket and cable transitions before accepting the 5 GHz path.

## Reproduce

After generating the six-layer board, run `make isolation-audit`. The [extractor](../../scripts/isolation_extract.py) reads existing fills without refilling or saving. The [analysis](../../scripts/isolation_analysis.py) and [map](../../scripts/isolation_map.py) write `build/isolation-audit/`. Reviewed board SHA-256 prefixes are `b2bd9859e04b` and `946452264e5e`. Generated KiCad identifiers can change on rebuild.

- `summary.csv`, `edges.csv`, `planes.csv`, `keepouts.csv` and `transitions-*.csv` use absolute KiCad millimetres. The 0.25 mm grid excludes six non-plated holes. The 2 mm edge band includes projected spans to corners.
- `references.csv` reports raw and adjusted centerline gaps, widths, lengths and exposed track area. Adjustment removes each net's own via radius plus 0.31 mm for clearance and clipping tolerance. `lands.csv` checks sensitive pads separately without that adjustment.
- `feeds.csv` projects vias within 1.5 mm onto each side including endpoints. At 0.05 mm off-pad sampling intervals it looks 1 mm beyond each edge for top ground. `proximity.csv` measures same-face copper gaps including lands. `parallel.csv` compares individual parallel trace segments overlapping at least 0.2 mm within a 2.5 mm gap. These tests cannot predict dB isolation, impedance or sensitivity. Use the [measurement criteria](../rev-d/plan.md#proposed-acceptance-criteria) before selecting a production layout.
