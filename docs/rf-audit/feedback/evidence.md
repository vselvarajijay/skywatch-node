# Engineering checks and evidence

[Issue register](README.md) · [Trace spacing](spacing.md) · [Review map](review.svg) · [Feed detail](feed-detail.svg)

## V1 · Confirm the actual stack and controlled geometries

The [saved PCB stack](../../../hardware/skywatch_receiver.kicad_pcb) and [order notes](../../../hardware/order-template.md) intend a nominal 1.6 mm, four-layer [PCBWay regular stack #1](https://www.pcbway.com/multi-layer-laminated-structure.html). This is the design intent. Obtain the fabricator's pressed stack before changing widths.

| Layer | Nominal construction | Review consequence |
|---|---|---|
| F.Cu | 35 µm, parts, RF, USB, signals and GND | Preserve In1 under RF, clock and USB. |
| Dielectric 1 | 0.1855 mm FR4, Dk 4.74 | Controls top impedance and field spread. |
| In1.Cu | 35 µm GND | One connected region with drill and antipad openings. |
| Core | 1.030 mm FR4, Dk 4.60 | Separates the two inner layers. |
| In2.Cu | 35 µm GND, +3V3, +5V | Immediate reference for back routes. |
| Dielectric 3 | 0.1855 mm FR4, Dk 4.74 | Check back signal geometry over actual reference copper. |
| B.Cu | 35 µm, signals, ground and supply bridges | Audit reference changes with both power and GND displayed. |

KiCad records dielectric loss tangent 0.02, two 10 µm mask layers, `copper_finish "None"` and `dielectric_constraints no`. [Build notes](../../../hardware/builder-notes.txt) specify ENIG. The listed copper and dielectric thicknesses add to **1.541 mm**, or 1.561 mm with both nominal masks. Confirm the finished thickness convention, plating, etched widths, mask, glass/resin construction, loss and frequency-dependent Dk. The difference from 1.6 mm nominal needs clarification, without assuming a manufacturing defect.

The [project's grounded coplanar estimate](../../../scripts/radio_budget.py) uses a uniform 0.25 mm trace, symmetric 0.30 mm gaps, 35 µm copper, 0.1855 mm height and Dk 4.74. It gives **49.81 Ω**. Changing only the assumed gaps to 0.25 or 0.40 mm gives 48.70 or 51.17 Ω. The model omits actual mask, asymmetry, pads, launch, bends, finite ground, vias and neighbors. Do not assign these three calculated values to discontinuous cross sections. Confirm single-ended 50 Ω and differential 90 Ω with a field solver on the approved process and a verification coupon if available.

**Inner RF routing is an alternative to evaluate.** The current top feed has adjacent ground and avoids signal vias. Moving it to In1 would cut the main reference. In2 has mixed copper and B.Cu is routed. Neither inner layer presently offers two uninterrupted enclosing planes. Compare a corrected outer grounded coplanar path with a deliberate stack redesign only if required by loss or isolation. Include both transitions and return vias in any buried-line option. See [Analog Devices on RF line geometry](https://www.analog.com/en/resources/technical-articles/pcbs-layout-guidelines-for-rf--mixedsignal.html) and [layout isolation](https://www.analog.com/en/resources/analog-dialogue/articles/high-fidelity-pcb-design-part-2.html).

## V2 · Set a frequency and a purpose for each via row

The [C5 channel list](../../../firmware/drone/main/main.cpp) requests channel 44 and channel 149, centered at [5220 and 5745 MHz](https://www.juniper.net/documentation/us/en/hardware/srx300-srx550-hm/topics/topic-map/srx-series-wifi-mpim.html). Check actual tuning success, occupied bandwidth, antenna range and significant harmonics. The [C5 module](https://documentation.espressif.com/esp32-c5-wroom-1_wroom-1u_datasheet_en.pdf) uses an external antenna. Its passive Wi-Fi and BLE listening mode does not imply a continuous 5.745 GHz transmitter on the PCB. The S3 BLE link can transmit.

One starting screen is [one tenth of the wavelength](https://resources.academic.cadence.com/pcb-design-and-analysis-resources/2024-rf-via-transitions-in-high-speed-designs). With frequency in MHz and length in mm, use `299792.458 / (10 × frequency × √εeff)`. These two columns illustrate air and a homogeneous bulk dielectric. The actual effective permittivity and mode depend on the geometry.

| Frequency | Air λ/10 | Dk 4.74 λ/10 |
|---|---:|---:|
| 137 MHz | 218.83 | 100.51 |
| 978 MHz | 30.65 | 14.08 |
| 1090 MHz | 27.50 | 12.63 |
| 2.4 GHz | 12.49 | 5.74 |
| 5.220 GHz | 5.74 | 2.64 |
| 5.745 GHz | 5.22 | 2.40 |
| 11.490 GHz, illustrative second harmonic | 2.61 | 1.20 |
| 17.235 GHz, illustrative third harmonic | 1.74 | 0.80 |

For the C5 path, try a **2 mm or tighter** fence in a comparison model and sweep pitch, offset, copper width and grounding. Reselect the pitch if higher-frequency content matters. For J3, 6.60 mm is already below the 1090 MHz bulk λ/10 estimate. It still leaves uneven side ground and may couple to other circuits. The reviewer’s highest-harmonic question needs an aggressor spectrum, digital rise times, field mode and allowed interference level. A received channel alone does not define those. Use separate criteria for launches, return vias at transitions, edge guarding and interior pour ties. A point’s distance to its nearest via is different from the pitch between vias along a fence.

## V3 · Simulate paths, then check coexistence

No CircuitRF interface or full-wave solver was available for this audit. No project data was sent to an external simulator. The plotted dimensions and existing lumped models cannot establish impedance along the whole route, crosstalk in dB, radiation or sensitivity. Use the current revision as the control in the following comparisons.

1. **Set acceptance limits first.** Specify allowable mismatch, path loss, in-band spur levels, receiver sensitivity degradation, supply ripple and radio performance for each supported mode. Record actual signal rise/fall times and source/load impedances. Use the [receiver budget](../../../scripts/radio_budget.py) and [circuit questions](../../../hardware/rf-review.md) as inputs.
2. **Extract representative structures.** Compare the present and proposed J3 corridor, J4–J5 transition, J2/SH1 entry and one weak edge. Include finite planes, nearest vias, clearances, connector launches, shunt ESD packages, nearby rails, case hardware and shield. Check mesh convergence and port reference planes. Evaluate return loss, insertion loss and coupling into victim ports. Use circuit models for matching and active components with realistic terminations. A 2D cross section alone cannot validate a 3D launch.
3. **Check with hardware when available.** Use calibrated and de-embedded VNA/TDR measurements on appropriate passive fixtures and controlled, terminated receiver tests. For voice measure sensitivity and SINAD across 118–137 MHz, with both gain states and LO tuning. Check potential spurs near 120 and 135 MHz and 3.072 MHz audio-clock multiples from 122.880 to 135.168 MHz. For 978 and 1090 MHz measure packet success versus input level and blockers. Check C5 receive performance in both bands and S3 BLE range with the final case and antenna arrangement.
4. **Toggle one source at a time, then combine.** Compare idle, the C5 advertising and serving a phone, C5 scanning, U24 serial traffic, LO tuning, I²S, USB, I²C and converter load steps. Record change in sensitivity, packet errors, noise floor, supply excursions and edge near-field scans. Include all antennas at 20 mm connector pitch, the jumper and shield lid. Treat the four radio functions as potential mutual interferers even when listening. Separate radiated, conducted and antenna-to-antenna coupling before picking a fix.

## V4 · Repeatability and review package

* Open the [front](../after/skywatch_receiver-F_Cu.svg), [In1](../after/skywatch_receiver-In1_Cu.svg), [In2](../after/skywatch_receiver-In2_Cu.svg) and [back](../after/skywatch_receiver-B_Cu.svg) copper plots with the [schematic](../../images/schematic.pdf), [net dimensions](../final-nets.md), [project](../../../hardware/skywatch_receiver.kicad_pro) and [native PCB](../../../hardware/skywatch_receiver.kicad_pcb). Open the [selectable net map](../../images/board-copper.svg) locally for interactive highlighting. These correspond to the current PCB hash. The older baseline in the parent directory predates the SMA moves.
* Recheck the [input manifest](../after/inputs.sha256) from the repository root with `shasum -a 256 -c docs/rf-audit/after/inputs.sha256`. Repeat the [pinned KiCad commands](../README.md#baseline-and-reproducibility) on a writable copy with all severities, all track errors and schematic parity. The audit used the stored fills. The project has no DRC exclusions. Minimum clearance is 0.15 mm, edge clearance 0.30 mm, hole clearance 0.25 mm and through drill 0.30 mm.
* **Coordinates and image registration.** Top view for every layer, x 100–164, y 93–181 increasing downward. The screenshots carry no revision identifiers. The dot image maps pixel (22,16)–(397,531) to the board rectangle. All 499 projected via centers fall within one pixel of a dark pixel, including supply and signal vias. Image 3 maps (22,20)–(727,987) approximately. All dimensions come from saved KiCad geometry rather than screenshot scale.
* **Ground.** Merge same-layer GND pads, tracks, vias and filled polygons with internal openings preserved. Subtract drills. [Regions](ground-regions.csv) are numbered largest first per layer. [Via attachments](ground-attachments.csv) sample the annulus 0.225 mm east of each center. ID 1 means largest on that layer. [Coverage](coverage.csv) uses a 0.25 mm grid of cell centers, with separately identified same-region results. The map uses geometric distance bands, independent of copper obstacles. [Inner ties](inner-returns.csv) report Euclidean distances. [Back projections](back-references.csv) remove 0.61 mm around each net’s own vias and show remaining centerlines over supplies or neither supply nor ground. Supply areas use saved fills before subtracting drill bores.
* **Feeds.** [Paths](feed-paths.csv), [side gaps](flanks.csv), [neighbors](feed-neighbors.csv), [J3 parallel tracks](j3-parallel.csv), [ground interruptions](j3-return-gaps.csv), [SMA rows](sma-rows.csv), [pad returns](feed-returns.csv), [via stations](feed-vias.csv) and [via summary](feed-via-summary.csv) are nominal geometry. For each straight take the midpoint of every complete 0.05 mm step, skip centers inside a pad of the feed, and search perpendicular from both trace edges. A via side uses the tangent at its projected station, with side A west for southbound and north for westbound paths. Pad-to-via distances use the land edge and via center. The direct-path check tries the nearest 30 GND vias and a straight segment to each over top ground, including via lands. A blank does not imply an open circuit.
* **After any authorized revision**, refill and inspect every layer, check shield crossings, return continuity, U40 overhang, [U24 rule areas](../../../scripts/rf_layout.py), J5 keepout, exposed-pad via treatment and assembly tolerances. Compare net and pin assignments, footprints, board outline, connectors and holes to the baseline. Require zero unconnected items and no new ERC, DRC or parity issues. Keep the [engineering checks](../../../hardware/rf-review.md) open until supported by measurements. No Gerbers, drill outputs or orders were created.
