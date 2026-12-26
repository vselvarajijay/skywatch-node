# Skywatch engineering review

**Open for review · Do not build.** Use the [KiCad project](../../hardware/skywatch_receiver.kicad_pro) at `b878611` as the four-layer control. Its hardware marking and [schematic](../../hardware/skywatch_receiver.kicad_sch) are Rev D. The Rev E routing trial preserves the circuit and all 527 reviewed pin assignments. No prototype measurements are available.

The receiver should monitor 978 and 1090 MHz aircraft, airband voice and Remote ID together while sending data and audio to a phone. Include active USB in the comparison. The [operating profiles](README.md) cover portable, fixed and busy airport or airshow sites.

## First review · Decide which circuits to keep

**Start with [J3 and the overload estimates](aircraft.md).** Then review USB startup, switch supplies and the radio architecture. The [decision sequence, acceptance targets and bring-up](plan.md) put both the circuit review and dev-kit tests ahead of placement.

### Evidence before choosing components

| Question | Finding | Evidence still needed |
|---|---|---|
| [Can J3 handle both strong and weak messages?](rf-model.md) | The linear model gives 11.68 dB gain at 978 MHz and 11.87 dB at 1090 MHz with the other arm matched at 25 °C. Compare a passive fixture and 6 dB pads downstream. | Module and SAW pulse ratings, allowable input at each stage, measured blocking, recovery and [independent counts](reception.md). |
| [Will voice sensitivity survive the power design?](if-threshold.md) | U6 bias depends directly on 5V_R. In the adverse chain even a small extra loss matters. | Measure 21.4 MHz sensitivity on a powered fixture, then verify J2 with the actual supply and oscillator. |
| [Can USB safely start the receiver?](startup-options.md) | An external 3 A-only qualification fixture is ready for review. It cannot meet the ordinary computer port use case. | Resolve controller response time, cable drop, inrush, load removal and default USB data and programming. |
| [Can the gain switches tolerate power loss?](switch-options.md) | Two adverse shutdown simulations exceeded CTRL limits. A local pull-up and open-drain path is a candidate. | Verify current transients and CTRL relative to SW_VDD through startup, brownout and forced shutdown. |
| [Is another radio needed?](c5-bench.md) | The eight-slot timing model limits four channels to at most 75% opportunity in six one-second broadcasts. Compare equal visits on the C5 kit. | Run a physical C5 kit against known traffic with the S3 quiet and streaming. Confirm delivery independently. |
| [Where should layout change first?](rf-model.md) | The control has one direct ground path per U46 ground pad. The six-layer study tests two per pad and a shorter D22 return. | Confirm the selected amplifier, shield, port protection and stack before placement. |

**Disposition** · Hold layout selection and prototype release. The bench code, simulated transients and copper geometry do not establish receiver performance. The remaining questions below require measured, vendor or reviewer evidence.

![Current 64 × 88 mm trial and the J3 path through U46 to both U24 inputs](rf-floorplan.svg)

![Proposed six-layer zones with fixed connector and mounting centers, for review only](proposal.svg)

## Performance comes first

[Compare the designs by measured reception and delivery](performance.md). The 64 × 88 mm board is the control. There is no area reduction target. Compare more separation and two dedicated ground references against that control. A 1 dB internal loss budget remains a proposal. Review absolute sensitivity and blocking separately.

The new host test delivered all audio frames while dropping telemetry under a deliberately restricted service rate. Check aircraft and drone report loss independently of audio continuity.

## Decisions for the reviewer

Please give each item a disposition of **retain**, **change** or **needs evidence**. Record the reason, limiting specification or measurement, test conditions and reviewer in the [18-test worksheet](rev-e-tests.csv). Flag any decision that changes the schematic, parts, connector locations or board size before committing to placement.

| Priority | Decision for the reviewer | Evidence to obtain |
|---|---|---|
| 1 | [Aircraft front end](aircraft.md) (T02–03) · Keep U46 ahead of the two SAWs, select before gain, or use a passive path? | Compare sensitivity, strong-message loss and recovery on each band. Include pulsed 1030 MHz interference. The model predicts only 0.235 dB input loss there before U46. Use calibrated inputs and packet counts. Verify input limits first. |
| 2 | [Power at USB attachment](usb-attach.md) (T10, T13) · Can J1 support startup before software checks the source? Does U43 need sequencing or a separate rail for U24? | Check both plug orientations, startup current, ripple, overshoot and load steps at the device pins. The initial tolerance model leaves 42.7 mV below U24’s upper supply limit before ripple and drift. |
| 3 | [Voice switch supply](switch.md) (T14) · Can U9 and U10 stay within their recommended range through power transitions? | At U3’s high corner R25 needs at least 14.18 µA combined at −1% R25 to keep `SW_VDD` at or below 3.3 V. There is no guaranteed minimum in the cited switch data. Check both gain states and control sequencing. |
| 4 | [Voice and interference](voice.md) (T04–06, T12) · Can the powered U7 input at 21.4 MHz, U5 mixer and U8 oscillator meet the voice target without degrading aircraft reception? | Check gain, termination, images and blocking. Sweep around 118.314286 and 134.314286 MHz voice tuning, where the seventh LO harmonic crosses the two aircraft bands. The [33 frequency checks](noise-checks.csv) predict where to look. All remain unmeasured. |
| 5 | [Remote ID](remote-id.md) (T01, T11) · Are missed messages caused by scanning, receiver sensitivity or delivery losses? | Compare fixed-channel and hopping reception with U40 BLE and USB off and on. Log actual listening time, received packets and queue drops. Verify the [timing alternative](scan-experiment.md) on U41 before adopting it. |
| 6 | [Protection and leakage](plan.md) (T15–16) · What can each port tolerate? | Establish cable exposure, residual stress and admissible inputs. Measure LO at J2, image rejection and both aircraft bands with the voice receiver tuning. |
| 7 | [Power and measurement access](plan.md) (T17) · Can we start and isolate each load? | Check independent enables, signal isolation, current limits and access before committing to a circuit. T18 follows selection of geometry. |

See also the [original RF questions](../../hardware/rf-review.md#please-check). Keep measured results separate from estimates.

## Assembly review · Confirm the process before placement

Check the [U43 supply comparison and parts discrepancies](power.md) before approving substitutions. L33 has conflicting manufacturer information. C121 is marked NRND by Samsung. Neither record has been changed in the design.

![Ground via centers and paste openings at U24, U40 and U41](module-vias.svg)

The [coordinates](module-vias.csv) compare GND via centers with the nominal front paste rectangles on these four lands. Of 31 centers, 26 fall in an opening. This geometry is unchanged from the Rev D reference. Actual hole treatment, stencil apertures and solder coverage are unverified.

The [ADSBee integration guide](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/) specifies filled and capped vias under both U24 MP pads and recommends them at adjacent RF ground pads. KiCad shows tenting. Obtain explicit process and inspection details for U24 and both ESP modules.

Reconcile the [builder notes](../../hardware/builder-notes.txt) specifying nominal 1.6 mm ENIG with the [board file](../../hardware/skywatch_receiver.kicad_pcb). The detailed stack totals 1.541 mm before mask and 1.561 mm including nominal mask, with copper finish set to “None”. Confirm pressed thickness, dielectric properties, finished copper, mask and impedance tolerances with the fabricator.

## Four-layer control history

[Perimeter stitching](edge-stitching.md) and the [U40 supply boundary](rail-study.md) add 33 GND vias in total. The wider cut passed DRC but opened gaps under four signals. The selected cut preserves the existing back-layer references. The remaining edge gaps and radio isolation still need review.

![Three power plane options under the S3](rail-options.svg)

## Second review · Check the final layout before a prototype

Use [the four- and six-layer comparison](six-layer/README.md#copper-from-kicad) and the [earlier work on J3, J5 and the U24 serial output](returns.md). [ERC](rail-copper/erc.json) and [DRC](rail-copper/drc.json) are clean. Recheck the [remaining spacing and ground gaps](../rf-audit/feedback/README.md), 50 Ω feeds, 90 Ω USB pair, shield, power loops and antenna keepouts across all layers. Verify enclosure fit. Review T18 and any changes since the circuit review. The saved enclosure models still obstruct J2 and J3.

After a physical prototype exists, record the [18 profile checks](acceptance.csv) with agreed limits, uncertainty and supporting measurements. Keep prototype approval and measured receiver performance as separate decisions.

## Independent review record for the six-layer experiment

**Reviewer assignment and both dispositions remain open.** Use the control for circuit decisions and the isolated trial only for comparing copper. The trial keeps Rev D placement to expose constraints that routing alone cannot solve. Before closing each [worksheet row](rev-e-tests.csv), record the reviewed board hash, role and name, disposition, evidence and any required rerun. Keep the original failures. A software audit cannot supply these signatures.

| Review | Decision or evidence needed |
|---|---|
| Circuit and RF, T02–06 and T15–16 | Establish allowable levels, gain and preselection ahead of U46, both aircraft passbands, IF loading, LO emission and antenna protection. Include the shield and the physical J3 launch. |
| Radio architecture, T01 and T11–12 | Compare strong-signal opportunities, actual misses, delivery and channel 6 latency. Decide whether the receiver needs more independent listen time, more separation or both. |
| Power and startup, T10 and T13–14 | Demonstrate source qualification, hold-off, discharge, shedding and fault captures. Verify U24 at its pins and the switch control relative to its local supply. |
| Assembly, T07 | Include the inherited drill intersections at FL2.1 (109.15, 133.50) and FL3.6 (109.56, 128.90) alongside the module process review. Coordinates are KiCad mm. Confirm filled and capped process, stencil and inspection or redesign the escapes. |
| Layout and release, T08–09 and T17–18 | Review the S3 west edge constraint, J3 launch and C5 route, ground paths, shield, impedance coupons, connector fit and independent bring-up access. Repeat on the selected physical stack and final circuit. |
