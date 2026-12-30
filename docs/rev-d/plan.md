# Rev D · Decisions before a prototype

No measurements or independent approvals have been recorded.

**First decision** · Does J3 need fixed gain, less gain, a bypass or selection ahead of gain? The [aircraft calculation](aircraft.md) separates strong wanted packets from interference. The [reflection and gain study](rf-model.md) identifies a 6 dB fixture comparison and local return issues. It cannot select a limiter. Complete the vendor and fixture checks before fixing the amplifier footprint or moving U41.

**Review now** · Use the [schematic](../images/schematic.pdf), [current RF paths](rf-floorplan.svg) and [engineering questions](engineering-review.md). The current circuit and 64 × 88 mm outline remain the reference. No circuit, placement, stack or build approval has been given.

## Work in this order

| Step | Work and decision | Evidence required to proceed |
|---|---|---|
| 1 · Electronics | [J3 overload](aircraft.md) T02–03, [USB attachment](usb-attach.md) T13, [rail limits and startup](startup-options.md) T10 and [switch sequencing](switch-options.md) T14. Review [IF sensitivity](if-threshold.md) and [voice](voice.md) T04–06 and antenna protection T15 in parallel. | Bound input levels, demonstrate weak and strong reception on reference fixtures, resolve default USB load and shedding, U24 supply headroom, U9/U10 control while unpowered and U7 loading. Document changes requiring circuit approval. |
| 2 · Radio architecture | Run [T01](c5-bench.md) on evaluation kits now with [independent trial counts](reception.md). U41 ESP32-C5 monitors Wi-Fi and BLE for Remote ID and holds the BLE link to phones. The radio in U40 ESP32-S3 is off. | Separate lost listening opportunities from actual on-channel misses and downstream drops. Decide whether scheduling suffices or a dedicated receive path needs space. |
| 3 · Independent review | Begin with steps 1–2. Ask an RF engineer to disposition gain, protection, LO emissions, radio count, ground returns and preliminary zones. Include power and assembly reviewers. | Record retain, change or needs evidence with names and results in the [worksheet](review-tests.csv). Resolve decisions that affect placement before routing. No independent sign-off yet. |
| 4 · Stack and floorplan | If the review calls for a new board, start with the six-layer candidate below. Review U24 thermal pads, filled and capped vias, C5 jumper, shield seams, antenna keepout and connector fit. | Fabricator stack and process confirmation, vendor impedance calculations, footprints and placement approved. Any schematic or mechanical change needs a separate decision. |
| 5 · Targeted EM | Use the old board only to check units, reference planes, ports, boundary conditions and mesh convergence. Simulate the selected 1090 MHz geometry and the strongest credible aggressor and victim on the new board. | Save port definitions, convergence, losses, coupling and sensitivity to fabrication tolerances. Compare with receiver budgets and a test coupon or VNA when available. The [bare-copper runs](../six-layer-study/em-trial.md) flag a J3 transition risk. The loaded system remains open. |
| 6 · Prototype | Repeat independent review on the final layout, return paths, changes, access, current limits and testability. Rerun ERC, DRC, schematic parity, net map comparison and copper layer review. | Seek separate prototype approval once the board can be powered and measured under controlled conditions. Measure first. Defer enclosure styling and final legends. Check mechanical fit and essential identification before any build. |

### Separate scheduling failures from RF interference

[Espressif lists sniffer reception with BLE scanning as C1](https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32c5/api-guides/coexist.html). Use repeatable, numbered broadcasts with randomized start phases and an independent reference capture. Test fixed Wi-Fi channels individually, BLE alone, channel hopping, then hopping with BLE. Repeat with no phone, a phone connected and idle, and a phone streaming, then add USB. Include the [880 ms timing case](remote-id.md). Log actual channel and dwell, callbacks, queue drops, UART and phone delivery. Compare strong and weak inputs separately.

For each required broadcast type and channel, aim for at least 95% of trials detected within 5 seconds for strong, valid transmissions repeated every second. Count misses in the denominator. Report confidence and worst gaps. If a fixed-channel test passes but opportunities vanish while hopping, compare [alternate timing](scan-experiment.md) and a dedicated listener. If on-channel sensitivity suffers only with U40 active, first investigate trace coupling and supplies. A development kit can resolve scheduling questions. Installed isolation still requires T11–12.

## Proposed acceptance criteria

Use the same device, firmware, gain, bandwidth, source calibration and cable losses for isolated and concurrent observations. Concurrent operation includes both aircraft bands, voice, Remote ID, phone streaming and USB. Repeat across [all three profiles](README.md) and record raw results, uncertainties and agreed limits in [acceptance.csv](acceptance.csv). These targets await review.

| Check | Proposed criterion and measurement |
|---|---|
| J2 airband | ≤1 µV RMS across 50 Ω (about −107 dBm) for 10 dB recovered audio SNR at 30% AM, 1 kHz tone, 3 kHz noise bandwidth, high gain. Test 118, 127.5 and 137 MHz and the worst channels in the sweep. |
| J3 aircraft | Require ≥90% valid messages at −89 dBm for 1090 MHz Mode S and −94 dBm for 978 MHz UAT at **J3**, including concurrent operation. These adapt the [module benchmarks](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/#specs) to a more demanding system test. Compare like waveforms. Report DF17 separately, with 90% and 95% threshold sweeps. |
| Internal interference | For every receiver, required input at the same threshold must rise by ≤1 dB from isolated to concurrent operation. Compare C5 only when actually listening. Preserve the absolute goals as well. |
| Noise | Separate ≤1 dB rise in integrated input-referred noise at fixed gain and bandwidth, with a shielded 50 Ω termination replacing the wanted source. Calibrate receiver gain and analyzer floor. Log discrete spurs separately. Where internal gain or noise is inaccessible, leave open and measure packet desensitization separately. |
| Maximum input and blocking | **Hold.** No safe J3 maximum or accepted site blocker mask yet. Obtain allowable levels for every stage, peak, average, duty cycle, recovery and simultaneous signals as described in the [J3 review](aircraft.md). Establish each port's required exposure from actual sites before choosing protection. A decoded packet at 0 dBm into U24 cannot qualify a board for 0 dBm at J3. |

For a maximum, pass only when measurement plus uncertainty is within target. For a minimum packet probability, require its lower confidence bound to meet the target. Use independent trials, a predeclared 95% confidence method and sufficient trials to resolve marginal results. Preserve failures and inconclusive results separately.

## Leakage, image rejection and outdoor ports

**Airband** · With 21.4 MHz IF and high-side injection, the LO spans 139.4–158.4 MHz and the image spans 160.8–179.8 MHz. Compare U5 LO-to-RF isolation, reverse transmission through the loaded second filter and U4, first-filter rejection and direct board coupling. [U4 amplifier data, p. 17](https://www.minicircuits.com/WebStore/dashboardPdf?model=PSA4-5043%2B#page=17) give 28.25 dB typical reverse isolation at 150 MHz, 3.3 V and 25 °C. Measure with the actual mixer terminations, shielding, tuning and gain states. Separate conducted leakage from pickup around the chain.

Measure absolute power at terminated J2 over the tuning range and record detector, bandwidth and cable correction. Use −57 dBm as a provisional upper limit for conducted leakage pending compliance review of the [conditional US test method](https://www.law.cornell.edu/cfr/text/47/15.111). Check harmonics and all other relevant emissions. Compare wanted and image input powers for equal recovered SNR, including weather-radio images. Check aircraft decoding around 118.314286 and 134.314286 MHz tuning where seven times the LO crosses 978 and 1090 MHz. Record [all suspect frequencies](noise-checks.csv).

**External cables** · J2/D4, J3/D21 and J4/D22 each shunt a [PESD5V0F1BL](https://assets.nexperia.com/documents/data-sheet/PESD5V0F1BL.pdf) to board ground. D5 on J2 is downstream of the first filter. Device ESD data do not qualify the assembled unit for cable discharge, installation surge or lightning. Review the connector shell and chassis return, clamp voltage at each protected input and the effect of protection capacitance on loss and matching. Determine the environment, test levels and required entry protection and bonding with a qualified installer and test lab before outdoor use. Repeat RF and functional checks after immunity testing.

## Six-layer starting point

This is for a possible later board, not for Rev D. The [six-layer study](../six-layer-study/README.md) tried it on an older Rev D.

Use [PCBWay regular six-layer option 1](https://www.pcbway.com/multi-layer-laminated-structure.html) as the engineering candidate. Select 6 layers, 1.6 mm, 1 oz outer and inner, 70% residual copper. The table lists finished thickness **1.55 mm ±10%**. Confirm copper coverage (the vendor recommends this variant above 60%), edge-launch SMA fit, plated thickness, solder mask, material loss, dielectric variation and impedance tolerances before fixing widths or gaps.

| Layer pair | Nominal pressed dielectric | Proposed use |
|---|---|---|
| L1–L2 and L5–L6 | 0.1195 mm 2116, Dk 4.45 | L1 components and short RF, L6 USB and selected signals. Keep L2 and L5 continuous GND except required clearances and antenna keepouts. |
| L2–L3 and L4–L5 | 0.4300 mm core, Dk 4.6 | Keep high-speed routes off these inner layers until their return paths are verified. |
| L3–L4 | 0.1750 mm 7628, Dk 4.74 | Power distribution and slow control. Check coupling and power boundaries. These layers are closer to each other than to either ground plane. |

Keep the three SMA positions fixed. Reserve the J3 input away from U41 signals, preserve J4 cable access, and isolate J2, U5, U7 and U8 from clocks and U43. Stitch outer ground to both reference planes around launches, transitions, shield and usable edges. Respect the U40 antenna clearance on every layer. Recalculate 50 Ω feeds and 90 Ω USB geometry on the confirmed fabrication stack. Compare full transitions before considering buried RF.

For EM review, include the launch, pads, returns, shield and transitions to the first device, then examine the splitter and 1090 filter route to U24 with explicit component reference planes. Model passive geometry separately from active gain and filtering. Choose the worst pair by aggressor spectrum, coupled power and victim margin. Include U41 digital activity beside J3 and U8 harmonics at the aircraft inputs in that ranking. Check port calibration and convergence on known geometry before trusting small coupling numbers.

## Bring-up on an approved fixture or revised board

The [existing circuit](../../hardware/parts.json) ties U43 and U47 enables to +5V and U3 enable to 5V_R. U24 shares the buck through FB5. Reset lines cannot independently remove power. The order below requires isolated fixtures or reviewed load switches and signal isolation. It cannot be enforced by firmware alone on Rev D.

1. Inspect unpowered rail resistance, polarity, soldering, shield clearance and shorts. Approve per-stage current limits, expected rail ranges and stop conditions. Terminate unused RF ports. Isolate external sources and prevent back-power through debug, UART, I²C and control lines.
2. Check the USB source and bootstrap path with downstream loads isolated. Monitor CC, cable current, TP24 (+5V), TP23 (+3V3), TP6/TP26 (GND) and enables. Exercise both orientations, loss of permission and reset. Hold radio traffic off.
3. Bring up the controller under the verified budget. Check U24 supply at FB5 and the module pins under load. Measure U47 output and L35 drop, then TP5 (3V3_R), SW_VDD and LOW_GAIN_F. Keep controls in bounded states through ramp and shutdown. Stop on unexpected current, heat, rail excursion or backfeed.
4. Enable one receiver at a time with approved bias and sequencing. Use TP1/TP2 for voice RF and TP3/TP4 for IF with calibrated low-loading access. Plan removable inline RF fixture access at U46 and the U24 branches without permanent stubs. Provide separate measurement access to 3V3_AMP, 3V3_A and the switch supply.
5. Once power, static behavior and input limits are verified, measure isolated receivers, then simultaneous operation with USB and BLE. Disable traffic and control drives before removing receiver power. Check brownout, hot restart and unplug captures before extended operation.

## Repeat the electronics checks

Run `make electronics-review` from the repository root. The pinned KiCad image runs eight calculations against the control circuit, including three independent ngspice comparisons. Inspect `build/six-layer/control/*.txt` before changing gain, switching or supply assumptions. In this run 81 targeted regression tests passed.

| Model output | Decision still open |
|---|---|
| `aircraft_review.txt` estimates 11.00 dB of matched gain at 1090 MHz. The module's 0 dBm decode point maps back to −11.00 dBm at J3 in that model. | Compare passive and amplified fixtures with calibrated blockers. This conversion establishes neither a maximum safe input nor a limiter threshold. |
| `startup_options.txt` predicts 1.092–1.448 A in the four 4.6 V load examples. | Demonstrate attachment, inrush, load permission and shedding under actual source limits before enabling the receiver. |
| `switch_options.txt` predicts a peak CTRL above VDD by 0.193 V at 0.05 V/µs and 0.468 V at 0.2 V/µs with 1 nF. | Capture both rail and control edges, including sudden power loss. The proposed fixture has no production approval. |
| `if_threshold.txt` allocates 8.840 µV at IF2 in the typical scenario. | Measure actual IF sensitivity and chain gain before accepting the J2 threshold. |
