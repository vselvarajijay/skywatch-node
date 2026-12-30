# Rev D · Ground return trial

**Now part of Rev D.** "Trial" below is the layout that was later adopted, and "Rev D" is the board before it. The change keeps the Rev D schematic, netlist, rule settings, stack, footprints, connector row, mounting holes and board dimensions. The four component moves and local routing changes test whether the existing 64 × 88 mm outline has room for better returns. They do not establish receiver performance or release a new hardware revision.

![Copper comparison at J3, J5 and U24](return-paths.svg)

## Changes verified in the filled board

| Location | Rev D | Trial |
|---|---|---|
| J3 feed to C93 and R98 enable pads | 0.450 mm separation | 0.825 mm. Both parts moved 0.375 mm toward U41. |
| J3 feed to C94 and C95 supply pads | 0.525 and 0.600 mm | 0.825 and 0.650 mm. C94 moved 0.30 mm west and C95 moved 0.05 mm east. |
| J3 side ground | No top ground between the feed and enable trunk over 3.452 mm. A separate gap sits beside the supply capacitors. | Ground restored on both sides of the straight feed. One new tie at (108.95, 107.65) mm and a short 0.17 mm ground strip beside C95. |
| J5 upper and lower shell lands | Nearest ground via centers 2.726 and 1.987 mm from pad edges | 0.575 and 0.600 mm. Four new ground vias outside the lands and the socket exclusion. |
| U24 serial output before R41 | 8.136 mm of the B.Cu centerline without adjacent In2 fill | 0 mm. Shifted the long section from x 117.10 to 116.10 mm, keeping the same vias, length and width. |

The J3 comparison projects ground found within 1 mm of each edge of the straight ANT2 segment onto its length. It includes actual pads, traces and via annuli as well as zone fill. For M_SUTX, exclude a 0.61 mm radius around its own via centers. The new [KiCad tests](../../tests/kicad/test_return_paths.py) also check the edges of the serial trace at 25 µm or smaller intervals and sample the ground in the former C5 enable gap.

**Rejected alternative.** Moving the In2 power boundary first restored the serial reference but introduced a 0.432 mm void under 3V3_A. The selected route leaves the boundary alone and preserves that supply reference. The fill around moved vias still changes locally.

**Tradeoff.** The C5 enable escape narrows from 0.20 to 0.16 mm beside U41. Clearance to an unused module pad reaches the existing 0.15 mm rule. The new J3 guard has a narrow section. Review fabricator margins, decoupling loops, impedance and coupling with the finished stack and solder mask. The new ground ties do not resolve all perimeter gaps or the module via-in-pad assembly questions.

## Evidence

| Layer | Before | Trial |
|---|---|---|
| Front | [Rev D](../rf-audit/after/skywatch_receiver-F_Cu.svg) | [Trial](copper/skywatch_receiver-F_Cu.svg) |
| Inner 1 | [Rev D](../rf-audit/after/skywatch_receiver-In1_Cu.svg) | [Trial](copper/skywatch_receiver-In1_Cu.svg) |
| Inner 2 | [Rev D](../rf-audit/after/skywatch_receiver-In2_Cu.svg) | [Trial](copper/skywatch_receiver-In2_Cu.svg) |
| Back | [Rev D](../rf-audit/after/skywatch_receiver-B_Cu.svg) | [Trial](copper/skywatch_receiver-B_Cu.svg) |

KiCad 9.0.9 found zero [ERC violations](copper/erc.json), [DRC violations, unconnected items or schematic mismatches](copper/drc.json), matching the [baseline](../rf-audit/feedback/README.md). No rules or exclusions changed. The [geometry comparison](copper/geometry.txt) removes file ordering and regenerated identifiers from the review. Only four passive placements, their pad positions, local tracks and vias differ. The three antenna feed centerlines are unchanged.

The independent test compares the PCB's numbered pads against all 527 [Rev D assignments](../rf-audit/after/pin-nets.csv), including intentionally unconnected pins. The project validator also compares the PCB with the current schematic, parts, component lists and generator. Run `make check-board check-checker simulate check-python check-firmware`. The PCB remains marked Rev D for this comparison. Use the branch and commit to distinguish the trial.

## Before deciding on a larger board

1. Verify the [input and regulator limits](power.md) and [voice switch supply](voice.md). Resolve the [aircraft front end](aircraft.md) and [C5 timing](scan-experiment.md) with evaluation hardware and characterized signals.
2. Compare the remaining [spacing, return and perimeter findings](../rf-audit/feedback/README.md) once the circuit constraints are settled. Check the antenna regions and jumper under the lid. Keep the present stack as a control when studying more space or layers.
3. Separate local geometry from RF performance. Compare weak-signal thresholds at J3 and J4 while the C5 resets, scans and serves a phone, with USB active. Measure sensitivity at 978 and 1090 MHz while tuning voice through the seventh-harmonic crossings. Run the [profile checks](acceptance.csv) before drawing field conclusions.
4. The CAD fit check passes for the current parametric design. The saved base and lid STEP files still block J2 and J3. Keep those print files on hold.
