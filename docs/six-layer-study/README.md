# Six-layer study

> **Layout experiment from Dec 26, based on an older Rev D without the FL4 filter. Not a current board. Do not review or order.**

The current board is [Rev D](../../hardware/README.md). The [six-layer board](trial/skywatch_receiver.kicad_pcb) is a controlled layout experiment on the Rev D circuit of that date. In this folder, "control" is the four-layer Rev D as it was then. Keep the two ground references for the next iteration. Resolve the J3 launch and the circuit choices before committing to the stack or a new floorplan.

![Ground returns on the four-layer board and six-layer study](isolation-comparison.svg)

## Readiness by phase

| Phase | Evidence available | Still required |
|---|---|---|
| 1 · Electronics | [Eight circuit screens](../rev-d/plan.md#repeat-the-electronics-checks), including ngspice comparisons. | Bound J3 input and blocking levels, compare gain options and measure powered IF. Resolve startup, source permission, rail margin, shutdown, port protection and sequencing before using this circuit. |
| 2 · Architecture | [17 passive C5 diagnostic profiles](../rev-d/c5-bench.md) compiled. Equal channel visits improve the modeled worst-channel opportunity for one-second traffic, with slower channel 6 detection. Production firmware is unchanged. | Measure actual reception with the C5's phone link off, idle and streaming, and with USB active. Decide whether dedicated listening hardware or a larger floorplan is justified. |
| 3 · Independent review | [Questions by discipline](../rev-d/engineering-review.md) and [T01–T18 worksheet](../rev-d/review-tests.csv). | Independent RF, power and assembly dispositions. No external sign-off recorded. |
| 4 · Layout | Separate six-layer KiCad project, [coverage and spacing audit](isolation-review.md), [trace-width study](trace-field.md), [rail and return checks](copper-check.txt). | Confirm press, impedance, mask, finished copper and via treatment. Re-evaluate placement around J3/U41, the shield and U40 after circuit review. |
| 5 · Simulation | [21 openEMS cases](em-trial.md) covering a waveguide control, the J3 pad and one ANT2/C5_EN coupling path. | Include actual connector, board edge, clamp, component and enclosure models. Rank active noise sources from measurements. Close the 1090 MHz path and most consequential coupling case on the selected design. |
| 6 · Prototype | [Parity and net comparison](proof.json), copper views below and [bring-up procedure](../rev-d/plan.md#bring-up-on-an-approved-fixture-or-revised-board). | A second independent review, approved current and input limits, hardware and calibrated bench results. All [18 operating-profile checks](../rev-d/acceptance.csv) are open. No prototype or fabrication data was produced. |

## What the changes buy

- **Ground and spacing.** The trial has 575 GND through vias, up from 408. Every one contacts both main reference pours. Back signal length outside adjacent ground fell from 301.69 to 4.56 mm after accounting for each signal's own transitions. The longest west edge interval is still 19.4 mm beside U40. The [edge list](trial/edges.csv) shows where a continuous fence would need placement changes. All [checked copper exclusions](trial/keepouts.csv) are clear. Allow room for these returns before shrinking the board.
- **RF and IF.** Both U46 ground pins now have two direct returns. J4 routes through the D22 land center. The three antenna feeds and the 50 Ω IF sections use 0.186 mm. Keep the 1.5 kΩ filter ends and high-impedance receiver nodes separate. [IF loading](../rev-d/if-threshold.md) remains open. In the 1090 MHz test fixtures, near-end ANT2 to C5_EN coupling fell about 4.5 dB, but J3 reflected power increased from about 2.5% to 6%. Measure a representative assembled launch before choosing the transition. These simulations cannot establish receiver sensitivity.
- **Power.** In2 carries the main +3V3 rail and In3 the main +5V rail, between dedicated references. Retiring two former pour bridges removed 11 redundant power vias. The [DC model](../rev-d/rail-study.md) uses 35 µm copper, a 20 µm barrel wall, 20 °C resistivity and illustrative simultaneous loads of 500, 600 and 19 mA. Relative to R115, predicted positive-rail drop at U40, U41 and FB5 changed from 2.24, 5.04 and 3.30 mV to 1.96, 3.47 and 1.23 mV. The 0.05 and 0.10 mm grids agree within 0.05 mV. This excludes regulator behavior, ground bounce, bead loss, load transients and thermal limits.
- **USB and audio.** USB remains on the front over In1 with 0.197 mm lines on a 0.450 mm pitch. Both orientations pass through U20 and match within 0.001 mm when walked separately, excluding resistor bodies. The [parallel-run table](trial/parallel.csv) shows the adjusted I²S spacing. The 49.93 Ω RF and 90.01 Ω differential estimates apply to uniform modeled cross sections only.
- **Mechanical and assembly.** All footprints, pad positions, mounting holes and the 64 × 88 mm outline remain fixed. No new via annuli touch lands. [38 existing contacts](trial/land-check.csv) include 33 drill overlaps and a tangent at C94.2. Inspect FL2, FL3 and the modules with the assembler. The CAD check still reports that the saved base and lid STEP files block J2 and J3. Do not print from those files. Verify connector fit at the actual finished thickness.

The nominal PCBWay six-layer option 1 model uses 1.484 mm of copper and dielectric before mask, 1.504 mm with the assumed mask. The [vendor stack selection](../rev-d/plan.md#six-layer-starting-point) lists a different nominal finished thickness of 1.55 mm ±10%. The KiCad trial uses the modeled sum before mask. No fabricator has confirmed that the dimensions, coverage, laminate losses, plating or mask assumptions match an actual press.

## Copper from KiCad

Views use the same top-side coordinate convention. Each link opens a vector image.

| Role | Four-layer control | Six-layer trial |
|---|---|---|
| Front | [F.Cu](control/skywatch_receiver-F_Cu.svg) | [F.Cu](trial/skywatch_receiver-F_Cu.svg) |
| Front reference | [In1](control/skywatch_receiver-In1_Cu.svg) | [In1](trial/skywatch_receiver-In1_Cu.svg) |
| Power and ground | [In2](control/skywatch_receiver-In2_Cu.svg) | [In2](trial/skywatch_receiver-In2_Cu.svg) · [In3](trial/skywatch_receiver-In3_Cu.svg) |
| Dedicated back reference | Shared with In2 power | [In4](trial/skywatch_receiver-In4_Cu.svg) |
| Back | [B.Cu](control/skywatch_receiver-B_Cu.svg) | [B.Cu](trial/skywatch_receiver-B_Cu.svg) |
| All severities | [ERC](control/erc.json) · [DRC and parity](control/drc.json) | [ERC](trial/erc.json) · [DRC and parity](trial/drc.json) |
| Per-net and transition data | [Reference coverage](control/references.csv) · [Vias](control/transitions-all.csv) | [Reference coverage](trial/references.csv) · [Vias](trial/transitions-all.csv) |

## Reproduction

Run these commands from the repository root. They do not start manufacturing exports or flash a device.

```sh
make electronics-review
make c5-review
make six-layer
make six-layer-review
uv run scripts/trace_field.py
uv run scripts/trace_field.py --geometry build/six-layer/amplifiers.json \
    --board build/six-layer/hardware/skywatch_receiver.kicad_pcb
```

[Solver output](field.txt) · [Straight-section samples](field-geometry.txt) · [Ideal scan timing](timing.txt)

The full trial project opens at `build/six-layer/hardware/skywatch_receiver.kicad_pro`. KiCad can assign different object IDs when regenerating. The [saved record](proof.json) identifies this exact trial and control by SHA-256. Both normalized maps hash the sorted (reference, pin, net) tuples using compact JSON and null for deliberate unconnected pins. All 527 mappings agree with each other, the exported schematic and parts data. The original schematic and project rules are byte-identical. Both boards passed KiCad 9.0.9 ERC, DRC and parity with zero findings and zero unconnected items. The [EM report](em-trial.md) documents separate solver reproduction and its limitations.
