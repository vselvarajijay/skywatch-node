# Skywatch Rev D · Phase 1 layout audit

**Historical baseline.** See [the completed layout review](results.md) for the final routing, smaller clockwise wordmark, and updated views. The placement study below predates those changes.

**Baseline at the start of Phase 1.** The board is connected and passes its saved KiCad rules. Two ADSBee top copper keepouts are missing, USB takes separate paths over mixed references, and several digital signals run under the voice receiver. The PCB and the intended manufacturer's stackups also disagree. Resolve these before release.

[All 106 nets](nets.md) · [Pin comparison](baseline/pin-nets.csv) · [ERC](baseline/erc.json) · [DRC and parity](baseline/drc.json) · [Routing details](routing-details.svg) · [Top edge proposal](sma-plan.svg)

Audited `b19bc0237ff1522fdd36de40a31dddad72d896b8` on `rf-layout-audit`. Only review documents and baseline evidence were added. No placement, copper, silkscreen, schematic, part, footprint, rule, fabrication or case file changed. No order or fabrication export. Coordinates throughout are absolute KiCad millimetres in top view, x right and y down. The 64 × 88 board spans (100, 93) to (164, 181). Subtract (100, 100) for placement script coordinates.

## Proposed top edge and branding

![Dimensioned concept with J3, J4 and J2 across the top](sma-plan.svg)

This is a **placement study**. It shows proposed positions, simplified bodies and selected neighbouring parts. The copper plots below show the actual board.

| Connector and proposed label | Present signal pad | Proposed signal pad | Change |
|---|---|---|---|
| J3 · ADS-B / UAT | (102.10, 110.00) | (112.00, 95.10) | Left to top, 90° final orientation |
| J4 · RID | (132.00, 95.10) | (132.00, 95.10) | Keep centered |
| J2 · AIRBAND | (161.90, 110.00) | (152.00, 95.10) | Right to top, 90° final orientation |

- The requested top row makes J2 and J3 the only proposed exceptions to fixed connectors. Use the existing [Samtec SMA-J-P-H-ST-EM1](https://www.samtec.com/products/sma-j-p-h-st-em1) footprints, with 12 / 20 / 20 / 12 mm spacing. Keep J1, J4, J5, holes and outline fixed. Copying J4's 8 mm courtyard gives 12 mm clear between courtyards. The outer courtyards clear H3/H4 at (103.2, 96.2) and (160.8, 96.2) by 1.85 mm horizontally. J3's courtyard ends at y 97.70, 1.35 mm above U41's. This checks plan geometry only.
- The shortest straight distances to unmoved C60.1 and L2.1 become 19.50 and 14.94 mm respectively. Real paths must clear U41 and enter SH1 at a gap. Move D21 and D4 to the launches, regroup the left input filter and U46 along the left side of U41, and reorient the right filter toward a north SH1 gap. Check moving the shielded group north as a unit if needed. Keep the divider, filters and U24 inputs compact. Test isolation with all three antennas attached.
- [Case geometry](../../scripts/case.py) currently cuts two side ports and one top port. Replace the side cuts with matching top cuts in a coordinated case revision. Its 11 mm diameter recesses leave 9 mm between recesses at this pitch. Check the actual antenna bases, finger/tool clearance, pigtail bend radius, shell, post and lid fit in 3D before locking placement. The existing case uses an estimated U41 socket location.
- Keep the original white [wordmark](../../hardware/skywatch-logo.svg) on matte black. Its current 14.5 mm span, x 139.95–154.45 and y 97.85–100.35, competes with the new J2 launch. The study centers it at **(142, 102)** between J4 and J2 above SH1, same size. Give protective parts and returns first choice of space. Keep the three function labels on one baseline where clear, with matching external labels on the lid. Use reverse silk locally if pads, the cable or hardware obscure a label. The lid logo is separate.
- Currently 11 of 179 footprint references are visible. In cleanup, group parts on consistent axes, use a common text size and orientation, restore legible references away from exposed copper, identify pin 1 and polarity, and inspect silk with the shield installed. Use the back for crowded references. Keep the shield lid, mounting hardware, test points and revision marking clear. The preview is a spacing guide, pending a real silkscreen clearance check.

## Baseline and reproducibility

The [schematic](../../hardware/skywatch_receiver.kicad_sch), [board and stackup](../../hardware/skywatch_receiver.kicad_pcb), [project rules](../../hardware/skywatch_receiver.kicad_pro), [part and pin source](../../hardware/parts.json) and [local footprints](../../hardware/skywatch.pretty/) are the inputs. The generated design also depends on [placement](../../scripts/layout.py), [board generation](../../scripts/board.py), [voice layout](../../scripts/airband_block.py), [board routing](../../hardware/routing.json) and [voice routing](../../hardware/airband-routing.json). Future edits must survive regeneration.

| Check | Baseline |
|---|---|
| KiCad 9.0.9 ERC, all configured severities | 0 errors, 0 warnings, 0 exclusions |
| KiCad 9.0.9 DRC, all track errors and schematic parity | 0 violations, 0 unconnected items, 0 parity differences |
| Independent connectivity | 0 unconnected items. 527 distinct reference/pin assignments, 472 assigned to 106 named nets and 55 intentional NC |
| Routed objects | 2,278 straight segments, 423 through vias including 276 GND, 10 filled board zones |

A read-only project mount initially produced eight footprint library warnings in each check. Running on an exact writable scratch copy allowed KiCad to resolve the project library. The copy compared equal to the input tree after checking. No rule was relaxed and no exclusions were added. Commands in the repository's pinned KiCad image, with the copied project in `/tmp/hardware` and output outside it, were

```sh
base=/tmp/hardware/skywatch_receiver
kicad-cli sch erc --severity-all --exit-code-violations --format json --output /audit/erc.json "$base.kicad_sch"
kicad-cli pcb drc --severity-all --all-track-errors --schematic-parity --exit-code-violations --format json --output /audit/drc.json "$base.kicad_pcb"
kicad-cli sch export netlist --format kicadxml --output /scratch/reference.xml "$base.kicad_sch"
```

[Input fingerprints](baseline/inputs.sha256) can be checked from the repo root with `shasum -a 256 -c docs/rf-audit/baseline/inputs.sha256`. Each numbered pad was compared by reference and pin with schematic XML and `parts.json`, collapsing repeated physical lands sharing one pin. Only U41.19 needed decoding of KiCad's `{slash}` escape in its NC name. Both raw spellings are in [pin-nets.csv](baseline/pin-nets.csv). This establishes the comparison baseline for later phases.

The project uses the Default class. Minimum track and clearance are 0.15 mm, copper to edge 0.30, via diameter 0.50, annulus 0.10, drill 0.30, hole clearance 0.25. Actual vias are 0.60 / 0.30. Default pair width / gap is 0.20 / 0.25. No separate `.kicad_dru` or impedance constraints were found. The existing ignored categories are `footprint_filters_mismatch`, `footprint_type_mismatch`, `missing_courtyard`, `npth_inside_courtyard` and `pth_inside_courtyard`. The exclusion list is empty.

### Before images and measurements

[F.Cu](baseline/skywatch_receiver-F_Cu.svg) · [In1.Cu](baseline/skywatch_receiver-In1_Cu.svg) · [In2.Cu](baseline/skywatch_receiver-In2_Cu.svg) · [B.Cu](baseline/skywatch_receiver-B_Cu.svg) · [Interactive net map](../images/board-copper.svg)

The [inventory](nets.md) and [CSV including endpoints](baseline/nets.csv) cover every named net, including clocks, rails and bias. Lengths are centreline sums including branches, excluding pad spans, zones, barrels and component internals. The [reference projection](baseline/reference-projection.csv) clips each outer track against adjacent filled GND, connected ground pads and vias less drills, and compares against power pours. Uncovered area uses the trace width, excluding pad areas as separate objects. The 0.61 mm proximity column helps identify clearance around a signal's own transition. It is a screening distance, not a pass threshold. [Via distances](baseline/via-returns.csv) give the nearest GND via by centre, without inferring loop inductance.

## Part identification

Roles follow the schematic pin map, [BOM](../../hardware/parts-list.csv), [RF design notes](../../hardware/rf-review.md) and linked device documentation. Locations are footprint origins.

| Ref | Part | Position | Board function |
|---|---|---|---|
| U3 | [LP5907MFX-3.3/NOPB](https://www.ti.com/lit/ds/symlink/lp5907.pdf) | 160.10, 138.84 | Low-noise regulator, `5V_R` to `3V3_R` for receiver and filtered branches |
| U4 | [PSA4-5043+](https://www.minicircuits.com/pdfs/PSA4-5043%2B.pdf) | 141.55, 109.35 | Voice LNA between the two input filters. U46 is the aircraft LNA |
| U5 | [ADL5350ACPZ-R7](https://www.analog.com/media/en/technical-documentation/data-sheets/adl5350.pdf) | 141.70, 127.14 | Mixer combining `MIX_RF` and `LO_IN` to produce `MIX_IF` |
| U6 | [MAR-6SM+](https://www.minicircuits.com/pdfs/MAR-6SM%2B.pdf) | 153.00, 116.24 | 21.4 MHz IF amplifier after FL1 |
| U7 | [Si4732-A10-GSR](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/data-shorts/Si4732-A10-short.pdf) | 153.80, 153.34 | AM receiver tuned to the IF at `AMI`, digital audio out |
| U8 | [Si5351A-B-GTR](https://www.skyworksinc.com/-/media/SkyWorks/SL/documents/public/data-sheets/Si5351-B.pdf) | 142.00, 142.04 | Synthesizer. CLK0 drives the mixer, CLK1 supplies U7's reference |
| Y1 | [XL2EL89CMI-111YLC-27M](https://www.lcsc.com/product-detail/C19711726.html) | 141.50, 148.04 | 27 MHz, 10 pF quartz crystal. Pins 1/3 on `XA`/`XB`, 2/4 grounded. Check BOM manufacturer YL against [YXC family sheet](https://datasheet.lcsc.com/datasheet/pdf/a84bd8d530dd46e4b0f6d0ee59d8a89c.pdf) |
| SH1 | [Laird BMI-S-203-F](https://res.cloudinary.com/greenchips/image/upload/sie/datasheets/bmi-s-203-f-laird-datasheet-150754934.pdf) | 144.00, 118.84 | Grounded 26.21 mm shield frame. BMI-S-203-C cover separate |
| U24 | [ADSBee m1421](https://raw.githubusercontent.com/PantsForBirds/adsbee/main/word/exports/datasheet_adsbee_m1421.pdf#page=9) | 122.30, 134.50 | 978 MHz UAT on pin 24, 1090 MHz Mode S / ADS-B on 26 |
| U40 | [ESP32-S3-WROOM-1-N16R8](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf) | 110.00, 174.25 | Main controller, USB, I²C, audio master. Its onboard antenna is unused, as phones connect to U41 |
| U41 | [ESP32-C5-WROOM-1U-N8R8](https://documentation.espressif.com/esp32-c5-wroom-1_wroom-1u_datasheet_en.pdf) | 120.10, 107.25 | Remote ID receiver and phone link, using the external antenna connector |

## Findings from the render

![Selected actual copper, U24 keepouts, U7 body and USB connections](routing-details.svg)

### A · Ground exists on top and across In1

The broad suspicion is rejected. F.Cu GND has 20 filled contours covering about 3,512 mm². In1 is one connected ground fill covering about 5,207 mm² before subtracting drilled area. At (156, 110), (108.2, 112) and (129, 98) the SMA runs have ground underneath. The full widths of all three antenna nets, the RF input chains, LO chain and `IF2` are supported by In1. Local antipads touch the edges of `ATT_IN`, `IF_HI` and `XB`. `ATT_OUT` changes layers at (141.8, 118.84) and (144.8, 121.14) with 3.953 mm on B.Cu.

In2 has 53 ground contours around +3V3 and +5V. Back routes cross these boundaries. In particular 9.146 mm of `I2S_BCLK` and 3.566 mm of `I2S_FS` are over +3V3. Repair the local return paths, preserve In1, and improve existing top ground stitching. Ground near `ANT2` at (108.20, 113.30) has its nearest GND via about 4.2 mm away.

### B · Right input and diagonal IF

Confirmed. J2 `ANT` enters SH1 through D4 and the first filter into U4, then the second filter and U5. The [receiver firmware](../../firmware/main/main/radio.cpp) programs a high-side LO at tuned RF + 21.4 MHz, about 139.4–158.4 MHz, and tunes U7 to 21,400 kHz. The diagonal is **21.4 MHz IF**. U5 feeds the switched attenuator, FL1 (ECS-96SMF21A15, 15 kHz passband) and U6. `IFA_OUT` crosses the wall carrying DC bias from L11 and IF. C23 blocks the DC. `IFA_PAD` feeds the 150 / 39 / 150 Ω pad R8–R10.

`IF2` runs from R9.2 (158.700, 121.815), past TP4, diagonally from (158.700, 132.640) to (150.330, 141.010), to L12.1 (150.330, 141.253). F.Cu 0.30 mm, no vias, 24.407 mm total including 1.420 mm to R10. The design target here is **50 Ω**. L12, C24, R13 and L13 form the high-impedance side `IF_HI` with 1.5 kΩ shunt termination. C25 couples it to `AMI` and U7.8 (149.355, 150.865). Neither this node nor FL1's 1.5 kΩ ends should be forced to 50 Ω. The design target does not establish the loaded match. Confirm receiver input capacitance, filter loading and parasitics at 21.4 MHz on the bench.

### C · Digital under U7

Confirmed. U7's chamfered body spans x 148.85–158.75 and y 151.39–155.29. `I2S_BCLK` crosses 7.116 mm on F.Cu and 1.134 mm on B.Cu within it. From the via (155.1, 152.2) the path goes through (152.5, 152.1), (150, 152.8) and (139.3, 163.5) toward U40.4 (118.75, 175.70). U40 drives the 3.072 MHz bit clock and 48 kHz frame sync. `SCL`, `SDA` and `I2S_DIN` have vias at (150.4, 153.6), (153, 154.4) and (157.7, 153.9). `CLK_32K` crosses at x 151 on B.Cu. `I2S_FS` and `SI_DOUT` also enter the outline. [All body crossings](baseline/u7-centerlines.csv).

### D · Long line beside Y1

Partly confirmed. The westbound line at y 148.60 between x 129.40 and 139.50 is `SCL`, the 100 kHz I²C clock shared by U40.17, U7.11 and U8.4. It runs for 3.059 mm under Y1 on B.Cu. The 27 MHz crystal traces `XA` and `XB` are short front traces, 1.849 and 4.746 mm. The SCL via at (143.4, 145.4) affects the edge of XB's reference.

The [synthesizer configuration](../../firmware/core/si5351.cpp) sets a separate 32.768 kHz clock. `CLK_32K` runs from U8.9 through (141.3, 141.24), (151, 150.94), (151, 156.74) and (152.9, 158.64), then R18 and `SI_RCLK` to U7.13. Its 22.205 mm rear segment clips the SCL antipad for 0.162 mm around y 153.6. The LO heads north into SH1.

### E · USB

The two long edge lines are `CC1_SENSE` (B.Cu, y 178.6, x 115.3–132.8) and `CC2_SENSE` (F.Cu, y 177.6 and 180.2) to U40.39 and .38. **The actual data pair separates much earlier.** At x 143, D+ and D− run at y 165.1 and 171.3. At x 137 they are on opposite layers. The 0.20 mm data routes have these totals.

| Path | J1 to series resistor | Resistor to U40 |
|---|---|---|
| D+ | A6/B6 → `USB_DP_C` → U20.4/.3 → R33.1, 6.980 mm, 0 vias | R33.2 (151.575, 168.90) → `USB_DP` → U40.14 (118.75, 163.00), 36.289 mm, 4 vias |
| D− | A7/B7 → `USB_DM_C` → R34.1 with U20.6/.1 branch, 17.305 mm, 2 vias | R34.2 (151.575, 170.40) → `USB_DM` → U40.13 (118.75, 164.27), 37.078 mm, 4 vias |

D− has about 7.98 mm of protection branch through (152.4, 169.7) and (153.6, 163.8) plus a 1.40 mm bridge. D+ enters and leaves the same ESD pad with a 1.40 mm bridge. These totals cannot determine end-to-end skew. D+ and D− run over +3V3 on In2 for 3.153 and 2.546 mm near x 120–124. Nearest GND vias are 8.57 mm from D+ (124.2, 161.9) and 5.95 mm from D− (120, 164.4). Use [ST's flow-through protection layout](https://www.st.com/resource/en/datasheet/usblc6-2.pdf#page=6) and [Espressif USB guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html#usb) for 90 Ω differential, matched paths, continuous reference and short returns.

### F · Supply widths and decoupling

**Insufficient evidence of thermal overload.** Confirmed indirect decoupling paths. +5V uses 0.40 mm branches with In2/B pours. J1 reaches the plane at (155.4, 163.4) and (155.4, 167.9). +3V3 uses pours and 0.30 mm branches. A narrow branch alone does not represent total current.

- U40.2 (118.75, 178.24) and U41.2 (111.35, 102.76) each use a 0.30 × 0.60 mm run to a single via at (117.6, 178) and (112.5, 102.5). At 35 µm copper and 20 °C, ρL/(wt) with ρ = 1.724×10⁻⁸ Ω m gives 0.985 mΩ per isolated strip. The module datasheets' 0.5 / 0.6 A source capability figures imply illustrative drops of 0.49 / 0.59 mV. These omit barrel, plane, temperature and transient effects. C92 and C95 use different vias at (120.2, 178) and (109.3, 101.8).
- U43.4 (111.14, 151.55) and C120.1 (112.95, 151.55) are 1.81 mm apart yet go through (110.7, 150.9) and (112.1, 151). U47.1 and C108.1 similarly use (104.3, 137.9) and (104.1, 139.9). Shorten these loops, keep `BUCK_SW` compact, and protect feedback. See [TI's TLV62569 layout](https://www.ti.com/lit/ds/symlink/tlv62569.pdf#page=13).
- [Divider calculation](../../scripts/simulate.py) with 220 kΩ / 51 kΩ ±0.1% and 0.588–0.612 V feedback gives +3V3 nominal 3.188 V, static 3.119–3.257 V. Only 43 mV remain to U24's 3.3 V maximum and 119 mV to the ESP minimum. Check startup, ripple, load steps, rail drop, plating and allowable rise. Also check `SW_VDD` after R25 against the [PE4259 recommended 3.3 V maximum](https://www.psemi.com/pdf/datasheets/pe4259ds.pdf#page=2) across U3 tolerance and minimum load. No part changes proposed.

### G · ESP32 antenna overhang

U40's PCB antenna spans x 101–119 and y 181–187, extending 6 mm beyond the board. **No copper intersects it on any layer.** Maximum copper y in this strip is 180.50 on F, In1 and B, and 180.00 on In2. `CC2_SENSE` passes close to the edge near (118, 180.3). Preserve the overhang. The only existing explicit footprint keepout is at J5. [Espressif's placement guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) favors this overhang and recommends 15 mm clearance inside the housing. The modeled inner wall at y 189 leaves about 2 mm at the tip. PCB overhang passes the geometry check. Enclosure clearance and installed antenna performance remain open.

### H · SMA impedance and stackup conflict

| Current signal pad | F.Cu length in mm | Width / vias | Reference and load |
|---|---:|---|---|
| J3 (102.1, 110) `ANT2` | 9.974 | 0.30 / 0 | In1 GND, D21 then C60, U46, splitter, FL2/FL3 to U24 |
| J4 (132, 95.1) `ANT3` | 11.327 | 0.30 / 0 | In1 GND, D22 to J5 |
| J2 (161.9, 110) `ANT` | 10.150 | 0.30 / 0 | In1 GND, 8.760 main to L2.1 (153.138, 110) plus 1.390 shunt arm L1/C5 |

At the three sample points in A, adjacent top ground begins about 0.3005 mm from either edge. Use the [project's finite-thickness grounded coplanar model](../../scripts/radio_budget.py) with 0.035 mm outer copper, nominal 0.30 mm side gap, symmetric prepreg and continuous ground. Results from `track_impedance(width, gap, h, Dk)` follow.

| Source | Outer dielectric h / Dk | Inner copper / core | 0.30 width | 0.25 width |
|---|---|---|---:|---:|
| Saved KiCad and `layout.py`, JLC04161H-7628 | 0.2104 mm / 4.40 | 0.0152 mm / 1.065 mm | 50.21 Ω | 54.69 Ω |
| [Build notes](../../hardware/builder-notes.txt), [order template](../../hardware/order-template.md) and [PCBWay regular #1](https://www.pcbway.com/multi-layer-laminated-structure.html) | 0.1855 mm / 4.74 | 0.035 mm / 1.030 mm | 45.55 Ω | 49.81 Ω |

With a fixed outer ground edge, narrowing to 0.25 opens the gap to 0.325 and gives 50.23 Ω for PCBWay. **All three are nominally near 50 Ω on the saved stack and low on the intended PCBWay stack.** These uniform-line estimates omit mask dielectric, copper profile, launches, bends, finite ground, component pads and tolerances. Do not infer physical impedance from DRC. Confirm the actual pressed dielectric, design Dk, finished copper and field-solved single-ended and differential geometries with the manufacturer before release.

### I · LO isolation and every SH1 crossing

U8.10 (141, 139.928) → `CLK_LO` → C30 → `LO_A` → R20 → `LO_B` → C31 → `LO_IN` → U5.3 (140.76, 127.39). R19/R21 provide shunts. All four nets are on F over In1, no vias, widths 0.30/0.30/0.30/0.25 and lengths 1.780/2.840/5.907/2.782 mm including branches. Closest measured top copper separation from LO to an antenna net is 20.47 mm, and to `IF2` 8.52 mm. At the mixer `LO_IN` is 0.75 mm from `MIX_RF` and 1.31 mm from `MIX_IF`. U8 clock pads are 0.15 mm apart. `IF_HI` is only 0.18 mm from the `LOW_GAIN` via at (149.7, 143.7). These are geometric separations. Isolation in dB and LO leakage need measurement.

The frame centre lines are x 130.995 / 157.005 and y 105.835 / 131.845. Intersections of tracks, fills, vias and pad geometry with that rectangle give the following complete net set.

| Net | Layer, width mm | Wall intersection | Pad relationship |
|---|---|---|---|
| `ANT` | F 0.30 | (157.005, 110) | East gap y 108.905–111.105 |
| `IFA_OUT` | F 0.30 | (157.005, 116.24) | East gap y 114.905–117.105 |
| `LO_B` | F 0.30 | (141, 131.845) | South gap x 140.065–142.265 |
| `3V3_R` | B 0.40 | (143.2, 131.845) | Below a front ground land |
| `LOW_GAIN_F` | B 0.20 | (144.2, 131.845) | Below the same ground land |
| GND | Four pours and grounded features | All sides, including vias at (130.7, 116.14) and (130.7, 121.14) | 24 front lands on SH1.1 |

No non-ground copper shorts a shield land. The smallest front clearance is 0.232 mm at the `LO_B` bend (140.229, 131.181). The two rear crossings are insulated but miss the requested gaps-or-inner-layers condition. [Ground stitching by land](baseline/shield-returns.csv) shows 3.068 and 2.895 mm from the southwest and southeast land edges to the nearest via centres, and 2.505 mm for the middle south pad. Improve those returns.

### J · Bare module pads and keepouts

Both modules are listed in [parts-list.csv](../../hardware/parts-list.csv). The existing local `build/skywatch-receiver-rev-d-pcbway/` assembly snapshot was read without regenerating it. Its `bom.csv` items 55 and 56 have quantity one each. In `placement.csv` U24 is top, 180°, (122.300, −134.500). U41 is top, 0°, centroid (120.100, −109.025), origin (120.100, −107.250). The negative y is the placement convention. Missing 3D bodies explain the bare appearance. Confirm part sourcing and placement against the eventual revision.

**U24 violates both vendor top copper keepouts.** [ADSBee m1421 `2.2, version 20261214](https://raw.githubusercontent.com/PantsForBirds/adsbee/main/word/exports/datasheet_adsbee_m1421.pdf#page=11) and the [linked land pattern](https://github.com/CoolNamesAllTaken/kicad-libs/blob/main/lib_fp/Custom_Module.pretty/PantsForBirds_ADSBee_m1421_Module.kicad_mod) forbid top traces, pours, vias and pads there. The [project footprint](../../hardware/skywatch.pretty/ADSBee_m1421.kicad_mod) omits both regions. Applying its 180° placement gives

| Approximate x range | y range | F.Cu intrusion |
|---|---|---|
| 116.650–119.150 | 128.400–134.245 | 0.20 mm `ADSB_RXD` at x 117.6 and 9.153 mm² GND fill |
| 116.650–119.150 | 142.355–145.695 | Same trace and 5.290 mm² GND fill |

No pads or vias enter either region. Even the unused LRFH pin 35 area needs clearance. Use board-level F.Cu keepouts, retain In1. Review the 4 + 9 vias in U24's two MP lands, ground pads, paste and vendor recommendation for filled and capped vias against the current tenting plan.

**U41 is the external-antenna 1U variant.** [Espressif Fig. 11-2](https://documentation.espressif.com/esp32-c5-wroom-1_wroom-1u_datasheet_en.pdf#page=55) shows no equivalent integral PCB antenna keepout or blanket under-body routing ban. `C5_BOOT_N`, `C5_IO27`, `C5_RXD` and `C5_TXD` run under the body x 111.1–129.1, y 99.8–121.0. Avoid sensitive RF routing here. Check connector clearance per [C5 layout guidance](https://documentation.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c5/pcb-layout-design.html). J5 has an all-layer exclusion at x 121.425–123.515, y 95.05–96.95. Review the local continuous EP lands with windowed paste at U41.29 and U40.41 against Espressif's segmented recommendations. Footprints remain frozen.

### K · Top connector and cable

Confirmed. `ANT3` connects J4.1 to J5.1 (124.05, 96.00) with D22.1 (127.20, 97.80) for ESD. There is no board connection to U41. The C5 uses its default ANT1 socket. Its optional ANT2 pad 31 (122.83, 100.05) is intentionally NC and unrelated to J3's `ANT2` net. The [assembly notes](../../hardware/README.md#antennas) require a **5 cm, 50 Ω U.FL-to-U.FL jumper** for 2.4/5 GHz between J5 and U41. J5 itself is item 25. The cable and shield cover are separate accessories, absent from both soldered BOMs as documented in the [order template](../../hardware/order-template.md).

## Work sequence following authorization

1. **Geometry and references.** Use the intended PCBWay regular #1 stack for nominal calculations. Resolve the stackup documentation, place J2/J3 on top, adapt launches, make U24 restrictions explicit and retain solid In1. Check case openings, cable and antenna clearance. Preserve all other connectors and mounting holes.
2. **RF and clocks.** Regroup input protection and filtering, minimize launches and unsupported stubs, stitch returns and SH1 lands. Route shield crossings through gaps. Keep LO and IF separate, preserve the high-impedance network and remove nearby digital crossings. Move local passives if necessary. Keep crystal loops compact.
3. **USB and power.** Reserve a common-reference pair corridor, orient U20 for flow-through, bring R33/R34 toward U40 and check actual path lengths. Shorten bypass paths at C120, C108, C92 and C95. Refill and check support before locking critical routes. Commit Phase 2 separately.
4. **Readability and release evidence.** Simplify low-speed tracks while preserving returns. Align labels and branding, add orientation marks and connector functions. Rerun all checks and compare pin assignments, immutable geometry, per-layer plots and rule settings. Commit cleanup separately. Have an RF engineer review insertion loss, mixer LO leakage, blocker susceptibility, 21.4 MHz matching and sensitivity, antenna coupling with the lid installed, supply transients and USB integrity before any fabrication decision.
