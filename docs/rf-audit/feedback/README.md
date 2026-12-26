# Skywatch Rev D · RF layout review

**Keep Rev D on engineering hold.** The main risks are gaps in the ground copper beside J3, changing reference planes under back traces and long board edges without ground vias. Start with those while keeping all three SMA positions. The screenshots identify real layout risks. Actual receiver sensitivity, RF isolation and emissions remain unmeasured.

Reviewed **26 December 2026** against `dd454b19ff3f52d28797ec435278111437ea4c73`. The [board](../../../hardware/skywatch_receiver.kicad_pcb), [schematic](../../../hardware/skywatch_receiver.kicad_sch), [rules](../../../hardware/skywatch_receiver.kicad_pro) and [parts](../../../hardware/parts.json) match the [saved design hashes](../after/inputs.sha256). See the [pin assignments](../after/pin-nets.csv) for end points. Fresh KiCad 9.0.9 [ERC](erc.json) and [DRC](drc.json) report zero violations, zero unconnected items and zero schematic mismatches. The design and rules are unchanged. No fabrication output was generated.

[Full-size board map](review.svg) · [J3 and J5 close-ups](feed-detail.svg) · [All 20 spacing boxes](spacing.md) · [Measurements and files for review](evidence.md)

![Ground via coverage, back traces over ground and power, and the 20 marked spacing areas](review.svg)

## What the five images establish

| Markup | Verdict | Investigate |
|---|---|---|
| 1 · red edges and blue fields | **Confirmed in part.** GND exists on both faces. There is no continuous perimeter fence. Several poured areas have long distances to the nearest tie. | G1–G4 |
| 2 · via dots | **Mixed nets.** All 370 GND and all 129 other via locations match dots. Treating all 499 dots as stitching overstates coverage. | G1, G2 |
| 3 · back copper | **Confirmed in part.** Some clock and data tracks run close together. Two boxes contain a single routed non-ground net. Other boxes point to a more consequential reference change. | R1–R3, [S1–S10](spacing.md) |
| 4 · inner power | **Confirmed geometry.** The S3 supply comes close to two edges. The rail feeds multiple loads. Its optimum area requires a power and return-path analysis. | P1, P2, G3 |
| 5 · RF and module | **Localized.** All SMA launches have ground via rows. J3 runs close to C5 reset and supply parts. The upper socket is J5, with a different ground and keepout problem. | A1–A4 |

## Priority 1 · Before committing to a new layout

### A1 · Make room for the J3 return

J3 is the left SMA in KiCad and the bottom SMA in the rotated assembly render. Its `ANT2` track runs at x 108.200 from y 99.450 to 114.225. It feeds D21 and the C60 input network **before the first amplifier**, U46. Both 978 and 1090 MHz depend on it.

* The `C5_EN` pads on C93 and R98 center at (109.25, 106.825) and (109.25, 108.525). Both clear the RF copper by **0.450 mm**. The local branch parallels it for 1.70 mm at 0.825 mm clearance. The trunk runs for 9.895 mm at 1.675 mm clearance. The nearest U41 pads to the straight run are 2.275 mm away. Reset is normally quiet, so test reset events and power noise separately.
* C94 and C95 put `+3V3` pads 0.525 and 0.600 mm away on opposite sides. Across y 101.666–103.306 there is no top GND within 1 mm on either side. From y 105.725 to 109.177 there is no top GND anywhere between the feed and the enable trunk. The east-side via gap reaches **6.60 mm**, y 104.45–111.05.
* In1 GND remains underneath. Near y 101.35 a supply via clearance approaches to 0.425 mm from the projected trace edge. The concern is side-ground continuity, geometry and coupling.

**First experiment** — reserve a consistent grounded corridor and move the C93/R98 escape toward U41. Compare a small change to the feed corridor with local C94/C95 relocation that preserves short supply and return loops. Consider moving U41 only if both fail. Keep J3, D21 protection, matching topology and the module restrictions intact. Compare impedance, feed loss and transfer from supply and enable to the input on both layouts.

![J3 ANT2 beside C5 control and supply pads, and J4 to J5 with its return copper](feed-detail.svg)

### A2 · Prove the launches and J5 cable transition

All three tracks are 0.25 mm on F.Cu, with **no signal vias** and continuous In1 GND under the signal copper. Each SMA has four rows of three ground vias at 1.20 mm pitch along each row. The nearest center is 0.55 mm from each SMA ground land edge.

| Port and first network | Length | Largest projected via gap on either side¹ | Samples missing nearby GND on at least one side² |
|---|---:|---:|---:|
| J3 (112, 95.1) · `ANT2` · D21, C60 | 21.695 mm | 6.60 mm | 126 / 379 |
| J4 (132, 95.1) · `ANT3` · D22, J5 | 11.327 mm | 5.75 mm | 1 / 170 |
| J2 (152, 95.1) · `ANT` · D4, L2 | 17.124 mm | 4.93 mm | 1 / 246 |

¹ GND via centers within 1.5 mm of the track centerline, projected along each side. Bends and the chosen radius affect the result. For J4 the via at (127.95, 96.40) lies just outside at 1.60 mm.

² Off-pad samples at 0.05 mm steps, looking 1 mm sideways from the track edge. Both measures screen layout geometry. Neither is an impedance tolerance. [Methods and exact coordinates](evidence.md)

**J4 deserves separate 5 GHz analysis.** J5 shell pads at (122.525, 94.525) and (122.525, 97.475) join top ground. The nearest GND via centers are 2.726 and 1.987 mm from their edges. The upper straight line to its nearest via crosses a gap. A straight path over ground to (127, 94) is 3.384 mm. D22 has nearby return vias. Evaluate closer ties outside J5's all-layer exclusion at x 121.425–123.515, y 95.05–96.95. Include D22 parasitics, both connectors, the 5 cm jumper, cable bends and the U41 external socket in the loss and match budget. The jumper is a separate [assembly accessory](../results.md#before-fabrication).

### R1–R3 · Restore predictable returns before widening spaces

Back tracks see mixed In2 copper. In1 remains farther away. A gap in In2 can divert return current even if DRC is clean. A nearby GND via helps a ground-to-ground transition. A change from ground to a supply also depends on local bypass impedance. [TI’s return-path guidance](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf#page=6) explains the mechanisms.

| ID | Measured on B.Cu | Investigation |
|---|---|---|
| R1 · ADSBee output | `M_SUTX` from U24.21 to R41.1, 11.718 mm on back. **8.136 mm** projects over no In2 ground or supply fill outside its via clearances, mostly x 117.10, y 126.855–134.700. This is upstream of the 1 kΩ series resistor. | Shift to a grounded corridor or restore continuous In2 GND. Preserve both U24 keepouts. Check activity at the module pin, pickup around the SAW paths and the edge at the far end of `ADSB_TXD`. |
| R2 · C5 serial | Of 58.536 mm of `C5_RXD`, 43.862 is over +3V3, 5.800 over +5V and 5.386 over GND. Boundaries include (115.50, 152.85) and (117.05, 148.00). `C5_TXD` crosses both rails too. | Compare bottom routes over reclaimed ground with front routes over In1, away from RF. Check actual edge rates during sustained 921600-baud traffic, boot and reset. |
| R3 · Other transitions | At (111.60, 160.40) `C5_TXD` is 4.62 mm from any GND via and 10.04 mm from a via joining both large inner ground regions. The corresponding distances at `ADSB_TXD` (113.90, 163.00) are 7.57 and 12.47 mm. `SDA` at (116.10, 163.00) measures 8.18 and 12.21 mm. | Review layer transitions and plane changes together. Inspect `ADSB_RXD`, `ADSB_SYNC`, `C5_EN`, `LOW_GAIN` and SDA too. Use actual bypass locations. Do not count an isolated annulus as a direct tie into a plane. |

[Individual reference changes](back-references.csv) · [Full projections](../after/reference-projection.csv) · [Every transition](inner-returns.csv) · [Firmware UART settings](../../../firmware/main/main/main.cpp)

### G1–G4 · Plan the fence with the module and power layout

**G1 · Edge fence.** Only **24 of 370 GND via centers** fall within 2 mm of any edge. The worst spans include corners, so these are lengths without a projected center in the selected band. Some contain mounting hardware, ports or antenna constraints.

| Edge | Centers | Largest empty span in band | Between consecutive centers only |
|---|---:|---|---:|
| North, y 93 | 16 | x 118–127 · 9.00 mm | 9.00 mm |
| East, x 164 | 2 | y 135.44–181 · 45.56 mm | 19.30 mm |
| South, y 181 | 2 | x 117.6–164 · 46.40 mm | 15.20 mm |
| West, x 100 | 4 | y 93–121.7 · 28.70 mm | 26.90 mm |

The pattern persists with [1.5 and 3 mm bands](edge-gaps.csv). Plan a return path along the east and south first and around each opening. Follow contiguous ground inward at obstacles. Check connector metal, screws, drill clearances, mask and antenna volume before considering any new via. Record every intentional break and evaluate edge fields.

**G2 · Interior ties.** All 370 GND vias reach the single connected In1 sheet. **316** also join the main In2 ground region. The other 54 reach local copper there. Only 229 connect directly to the largest ground region on all four layers. In the reconstructed copper, every GND region on F / In1 / In2 / B has a through tie. This proves connectivity only. On a 0.25 mm grid excluding the four mounting bores, 22.3% of board samples lie more than 4 mm from a GND via. The largest sampled distance is 13.73 mm near (143.13, 180.88). Excluding a 4 mm rim still leaves a maximum of 10.55 mm. Front GND region 5 along U40 has one tie at (102.40, 179.30). Its far end is 14.76 mm from that tie despite a nearby via on a different front region. Rear GND region 7 near x 115–117 also has just one tie. Prioritize returns beside sensitive routes and transitions over a uniform grid.

**G3 · U40 limits west-edge access.** Pins 27–40 run down x 101.25. Their lands leave 0.50 mm to the edge and 0.37 mm between adjacent pads. A straight row of 0.60 mm vias cannot fit there. Neither the west nor south 1 mm strip beside the module has In2 GND. There are 11 ground vias under the on-board body and zero directly into the main In2 sheet. Try reclaiming a GND margin from the rail and using an inset row, checking `CC2_SENSE` at y 180.3. **Only if necessary**, study shifting U40 east while keeping its antenna off-board and rechecking USB, mounting clearance and case fit.

**G4 · Antenna and housing.** The S3 antenna overhang at x 101–119, y 181–187 is clear on all four layers. Preserve that volume. The [modeled inside wall](../../../scripts/case.py) is about 2 mm beyond the tip. [Espressif recommends 15 mm clearance inside the housing](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html). Assess a local case change and compare BLE sensitivity, range and orientation with the enclosure open and closed. The S3 host ground under the module body has a different purpose from the antenna clearance.

### P1–P2 · Size the supply from electrical requirements

**P1 · Copper allocation.** The [layout definition](../../../scripts/layout.py) reserves In1 for ground, with In2 power on the digital side. The S3-side +3V3 region covers 594.0 mm² and reaches within 1 mm of the south and west edges. It covers 306.56 of 351 mm² under U40's on-board body, with In1 GND between the module and supply. The C5-side +3V3 region covers 756.3 mm², at least 6.6 mm from the edge. The +5V region covers 300.1 mm² at least 3.2 mm in. The two +3V3 regions join via a B.Cu bridge at x 121.7–125.6, y 146.9–161.6. Check its three-plus-two vias, current crowding, edge field and the space available for returns. [Zone dimensions](power-zones.csv) · [Module windows](module-regions.csv)

**P2 · Supply margin.** U43/L33 supply U40 and U41 directly. The same rail also feeds U24 through FB5. BLE average current alone cannot size that rail. The [existing divider model](../../../scripts/simulate.py) gives 3.119–3.257 V on the nominal 3.19 V rail named `+3V3`. Against the [project limits](../README.md), only 119 mV downward and 43 mV upward remain before other effects. Compare the current pours with an inset alternative for DC drop, transient impedance, decoupling loop area, converter noise and simultaneous load steps. Measure at U40, U41 and both sides of FB5, including startup and USB input extremes. Check `SW_VDD` independently. Avoid shrinking the entire rail on appearance alone.

## Priority 2 · Local isolation and receiver performance

* **A3 · Aircraft chain.** U46 ground pads 2 and 4 have via centers 1.134 and 1.200 mm away center-to-center. Review the return loops, bias feed, amplifier stability, splitter, SAW grounding, blocker tolerance and whether a separate shield would help. `SAW_A`, `SAW_B`, `ADSB_RF` and `UAT_RF` retain direct In1 ground. Test 978 and 1090 MHz separately and together.
* **A4 · Airband and shield.** J2 and the 21.4 MHz `IF2` run over In1. U8's LO is 139.4–158.4 MHz for the stated tuning range. Near U5 it approaches `MIX_RF` to 0.75 mm. All 24 SH1 lands are grounded with a nearest via within 0.795 mm of each land edge. [Five crossings](../results.md#rf-ground-and-shield) use pad gaps. Verify the lid contact, leakage at J2, IF match and gain-state isolation. Retain the [open circuit questions](../../../hardware/rf-review.md), including overload, image rejection and Si4732 sensitivity at this IF.
* **S1–S10 · Spacing.** [All 20 marked regions](spacing.md) are matched to nets. Work on the IF switch, crystal escape, I²S bus and reset lines before LED jogs. Preserve the USB pair.
* **V1–V4 · Verification.** [Stack, frequency, simulation and bench plan](evidence.md) covers the 5 GHz path, simultaneous radios, manufacturing constraints and acceptance evidence. Agree loss, isolation, sensitivity and supply limits with the RF engineer before choosing a layout.

**Recommended sequence** — confirm the stack and budgets, compare J3 and J5 alternatives, then co-design In2 ground, power and signal returns. Fit the perimeter around that geometry, clean the remaining spacing, and rerun connectivity and RF checks. No connector move or layer-count change is justified by these pictures alone.
