# Skywatch Rev D layout review

[Top with solder mask](after/mask-top.png) · [Back with solder mask](after/mask-bottom.png) · [Top tracks](../images/board-top.png) · [Back tracks](../images/board-bottom.png) · [Selectable copper map](../images/board-copper.svg) · [KiCad PCB](../../hardware/skywatch_receiver.kicad_pcb)

The board passes KiCad 9.0.9 ERC, DRC and schematic parity with zero unconnected items. **Engineering review is still required before fabrication.** The two masked renders use the saved PCB. Gold track highlighting in the other renders uses a temporary display copy. Missing 3D models, including U24 and U41, leave some pads visible.

## What changed

The [original audit](README.md) records the evidence at `b19bc02`. Phase 1 saved it in `d899ba6`. Phase 2 (`9692226`) placed J3, J4 and J2 on a common top edge at 20 mm pitch, rerouted the critical nets and added ground returns. Phase 3 simplified the remaining routes, separated the enable and boot lines from the aircraft feeds, exchanged the locations of R99 and R100 to remove a crossover and aligned the legends. The layout is generated from hand-defined paths. No whole-board autorouter was used.

| Geometry | Original | Critical routing | Cleanup |
|---|---:|---:|---:|
| Straight track segments | 2,278 | 1,665 | 1,055 |
| Segments shorter than 0.25 mm | 975 | 557 | 132 |
| All segment lengths added, mm | 1,961.250 | 2,044.411 | 2,043.577 |
| Ground vias | 276 | 373 | 370 |
| Other vias | 147 | 133 | 129 |

Each straight centerline is horizontal, vertical or at 45° within KiCad coordinate rounding. Segment counts include pad fanouts and collinear joins. Total length increased primarily with the new launches and clock detours. The board locks 782 critical segments and 457 vias, including the ground stitching.

The three SMA functions share a baseline. USB-C, BOOT, the indicator row and supply test points have front labels. Ten principal references remain on the front and 165 appear on the back, viewed from underneath. U24 and Y1 gained pin-one dots alongside existing footprint and polarity marks. The 12.5 mm wordmark runs clockwise down the right edge from y 100.90 to 113.40. Its leftmost ink at x 159.45 aligns with the left edge of H4's 2.7 mm bore. All coordinates are KiCad millimetres viewed from above.

## Evidence

| Check | Original | Cleanup |
|---|---|---|
| ERC, all severities | [0](baseline/erc.json) | [0](after/erc.json) |
| DRC, all track errors, unconnected, parity | [0 / 0 / 0](baseline/drc.json) | [0 / 0 / 0](after/drc.json) |
| Named nets with dimensions, layers, vias | [106](nets.md) | [106](final-nets.md) |
| Unique reference and pin assignments | [527](baseline/pin-nets.csv) | [527](after/pin-nets.csv) |
| Input SHA-256 values | [Before](baseline/inputs.sha256) | [After](after/inputs.sha256) |
| Front copper | [F.Cu](baseline/skywatch_receiver-F_Cu.svg) | [F.Cu](after/skywatch_receiver-F_Cu.svg) |
| Ground plane | [In1.Cu](baseline/skywatch_receiver-In1_Cu.svg) | [In1.Cu](after/skywatch_receiver-In1_Cu.svg) |
| Ground and supply regions | [In2.Cu](baseline/skywatch_receiver-In2_Cu.svg) | [In2.Cu](after/skywatch_receiver-In2_Cu.svg) |
| Rear copper | [B.Cu](baseline/skywatch_receiver-B_Cu.svg) | [B.Cu](after/skywatch_receiver-B_Cu.svg) |

The [same commands and rule settings](README.md#baseline-and-reproducibility) ran against a fresh writable copy, compared back to the source. No exclusion or rule relaxation was added. KiCad's schematic XML, the PCB pad map and the parts pin map agree on all 472 connected pins and 55 intentional NCs. The two sorted pin CSVs are byte-identical with SHA-256 `8314416243397aa24c068fd1df18c62933e574f687fe5a4e10b4e15a4738053c`. To repeat the saved comparison, run `cmp docs/rf-audit/{baseline,after}/pin-nets.csv` in bash or zsh. Only the PCB hash changed in the input manifest.

[Geometry checks](after/layout-checks.json) preserve the 64 × 88 outline, 179 footprint identifiers and values, all holes and all connectors except the requested moves of J2 and J3. Other position or rotation changes cover D4, D21 and L1 at the RF inputs, C93–C95, C108, R98–R100 at the supply and control connections, R33, R34, U20 and R93 around USB, and R90 near U40. The schematic, project rules, parts list and footprint sources remain unchanged. A fresh board from the generator compared equal using [compare.py](../../scripts/compare.py). The Python checks passed all 50 tests. The project's circuit simulations and the case source geometry check also passed.

## RF, ground and shield

The build notes and [PCBWay regular #1](https://www.pcbway.com/multi-layer-laminated-structure.html) were used as the intended nominal stack. The board had recorded a different JLC stack. The revised stack uses 35 µm copper, 0.1855 mm outer dielectric with Dk 4.74 and a 1.030 mm core. The [grounded coplanar model](../../scripts/radio_budget.py) gives 49.81 Ω for 0.25 mm width and 0.30 mm side gaps over In1, versus 45.55 Ω for the original 0.30 mm width on this stack. Confirm pressed dimensions, finished copper, Dk, etch profile, mask and the actual launch and pad discontinuities with the fabricator. These are uniform-line estimates.

| Top port and signal pad | Net to first stage | F.Cu sum before → after, mm | Final width / reference / vias |
|---|---|---:|---|
| J3 ADS-B/UAT (112, 95.10) | `ANT2` to C60 via D21 | 9.974 → 21.695 | 0.25 / In1 GND / 0 |
| J4 Remote ID (132, 95.10) | `ANT3` to J5 via D22 | 11.327 → 11.327 | 0.25 / In1 GND / 0 |
| J2 Airband (152, 95.10) | `ANT` to L2 with D4 and input shunts | 10.150 → 17.124 | 0.25 / In1 GND / 0 |

The top row lengthens the outer feeds. Totals include the required matching and protection connections. No back-layer track projects across those three feeds, `SAW_A`, `SAW_B`, `ADSB_RF` or `UAT_RF`. The existing top ground pour was retained and restitched. In1 forms a single connected ground fill. [Layer projections](after/reference-projection.csv) compare the actual fills against the centerlines and copper areas. Clearance around a signal via interrupts its own reference locally.

All 24 shield lands are grounded. The greatest [land-edge to nearest GND via center distance](after/shield-returns.csv) decreased from 3.068 to 0.795 mm. The closest front non-ground copper to SH1 is the `LO_B` bend, 0.257 mm away. All five non-ground crossings now align with gaps between lands. GND also spans the perimeter on every layer.

| SH1 crossing | Layer | Position |
|---|---|---|
| ANT | F | (152.835, 105.835) |
| IFA_OUT | F | (157.005, 116.240) |
| LO_B | F | (141.000, 131.845) |
| 3V3_R | B | (146.300, 131.845) |
| LOW_GAIN_F | B | (147.300, 131.845) |

U8 drives U5 through `CLK_LO`, `LO_A`, `LO_B` and `LO_IN` on F over In1, with no transitions. Closest top copper spacing to any antenna feed is 20.47 mm and to `IF2` is 8.52 mm. The mixer brings LO within 0.75 mm of `MIX_RF`. The long diagonal is the 21.4 MHz `IF2` path up to the impedance transformation at L12, 24.407 mm including the branch, 0.25 mm wide, nominal 50 Ω. The `IF_HI` and crystal filter terminations are separate matching networks. Review the loaded response and actual LO leakage.

## Clocks and data

Only local power and ground tracks remain [under U7](after/u7-centerlines.csv). The crystal traces `XA` and `XB` remain 1.849 and 4.746 mm on F with no vias. No rear track runs beneath Y1's body. `CLK_32K` increased from 23.595 to 27.192 mm. I²S bit clock and frame sync increased from 55.900 and 57.950 to 64.241 and 67.324 mm to stay over ground and clear the receiver. I²S data is 57.856 mm. Each of these three audio runs uses four vias with a [ground via](after/via-returns.csv) within 1.61 mm of each transition. Their centerlines remain over ground outside their own via clearances.

Some projections remain across intervening ground planes. Rear `SCL` crosses the crystal leads at (141.50, 145.40) and (142.36, 145.40), `LOW_GAIN_F` crosses `IF2` orthogonally at (151.10, 140.24), and `3V3_R` crosses `LO_IN` at (139.65, 128.59). Check coupling, clock edges and receiver noise in operation. The [reference table](after/reference-projection.csv) also shows slower controls with mixed references, including 11.184 mm of `SDA` above +3V3 and 7.932 mm above +5V on In2.

## USB and power

USB now runs on F with no signal vias, through both channels of U20 at (151.60, 165.60) to R33 and R34 near U40. The main pair is 0.25 mm wide with 0.20 mm edge spacing, with 0.20 mm wide links at the A contacts. In1 extends at least 0.224 mm past the projected USB data tracks and pads. The [Espressif guide](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html#usb) gives a 90 Ω differential target.

| Measured centerline path | D+ mm | D− mm |
|---|---:|---:|
| U40 to series part | 2.07353 | 2.07353 |
| Other end of series part to J1 B6 or B7 | 35.94543 | 35.94543 |
| Other end of series part to J1 A6 or A7 | 38.80112 | 38.80112 |

Skew is below 0.001 mm for both plug orientations, excluding component internals. The net inventory includes both contact branches, so its sums differ. A 2D electrostatic estimate uses a symmetric odd mode, an ideal ground boundary at the pair center, 0.30 mm coplanar gaps, 35 µm rectangular copper and 2 µm local mesh. With an assumed 10 µm mask of Dk 3.5, the odd-mode and air capacitances are about 128.59 and 42.50 pF/m. Using `Zdiff = 2 / (c × √(Codd × Cair))` gives about 90.2 Ω, versus 92.8 Ω bare. Validate the field solution, the pad escapes, ESD parasitics and the USB eye. The [ST USBLC6-2 example](https://www.st.com/resource/en/datasheet/usblc6-2.pdf) includes a local 100 nF VBUS capacitor absent at U20. Review this separately. No component was added.

U40/C92 and U41/C95 now use 0.65 mm direct supply links. U47/C108 and U43/C120 use 0.60 mm VIN links. The latter retains separate ground returns to local vias. At 35 µm copper and 20 °C, using resistivity 1.724 × 10⁻⁸ Ω m gives approximately 0.76 and 0.82 mΩ per mm respectively. Plane and via resistance, simultaneous peak currents, temperature rise, buck loop behavior and transient droop remain unverified. The modeled +3V3 static range of 3.119–3.257 V leaves little upper margin for U24. Review rail transients and `SW_VDD` before release.

## Before fabrication

1. Confirm the stack and single-ended and differential geometry with the board house. Have an RF engineer review the [receiver design](../../hardware/rf-review.md), antenna launches, shunt loading, IF match, splitter and filter insertion loss, LO leakage and receiver desensitization with all radios active. Scope the clocks, USB and supplies. Electrical rules and the existing circuit simulations cannot validate RF performance.
2. Both [vendor top copper restrictions](README.md#j--bare-module-pads-and-keepouts) under U24 are now explicit board rule areas, clear of top copper, pads, vias and tracks. Check the module's exposed-pad via filling, capping, paste and assembly process. Confirm the shield lid, solder access and all orientation marks against the actual parts.
3. U40's antenna overhang at x 101–119 and y 181–187 remains free of tracks, vias, pads and pours on all four layers. The modeled housing wall leaves about 2 mm at the tip. Review the [15 mm clearance recommendation](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) and perform an installed antenna test. U41 uses its own socket. The 5 cm, 50 Ω U.FL jumper from J5 and the shield lid are separate accessories outside the board BOM.
4. Verify antenna-base clearance at 20 mm pitch, screw heads, shell, module heights and cable bends. The [case source](../../scripts/case.py) and [rendered assembly](../../hardware/README.md#case) show three top openings. Existing printable case files and old order packages predate this layout. No fabrication files were generated or orders placed.
