# T10 and T13 · Power admission and receiver bias

**Recommendation for a separate fixture.** Test the full receiver first on a 5 V Type-C source advertising 3 A, with all high loads behind a protected switch. Leave them off on default and 1.5 A sources until a lower-power mode has a measured budget. This experiment sacrifices bus-powered operation and flashing on ordinary computer ports. Preserve the USB data requirement and test a suitable powered data hub separately. No source requirement, part substitution or circuit change has been approved.

**Two new risks** affect this choice. Extra series drop changes the current of U6 in the voice IF path. Releasing a digital load may exhaust U24's voltage margin in less than one switching cycle. Capture both before selecting the input path or divider.

## What is connected now

The [schematic](../images/schematic.pdf) connects J1 VBUS directly to U43 and U47, and through FB4 to U3 **and R7**. All three regulator enables follow their inputs. Disabling only U3 leaves the U6 branch powered. Disabling only U41 or U24 by reset leaves its rail energized. R31/R32 terminate CC, and R91/R92 expose the pins to U40 during startup. See the [CC analysis](usb-attach.md) and [power inventory](power.md). No code running on U40 can control what precedes its own startup.

## Candidate control circuit for review

The proposed fixture separates an always-on controller from a switched 5 V output. First use a programmable load in place of the board. Do not attach a second USB power source or connect a second set of CC pull-downs in parallel.

| Stage | Implementation to evaluate | Failure condition to test |
|---|---|---|
| Connector | [STUSB4500L §§2–3, 7](https://www.st.com/resource/en/datasheet/stusb4500l.pdf#page=6) owns CC1/CC2. Pair each CC pin with its DB pin. Use the VBUS-only reference circuit including VBUS sensing, discharge components and decoupling. In a revised circuit omit the old CC pull-down and ADC paths. | Plug reversal, debugger accessories, fault recovery, leakage, VBUS already present and attached current changes. ST lists 210 µA maximum at its 5 V, 25 °C test point. Its default nominal overvoltage threshold is 5.75 V. |
| Always-on logic | [TPS7A2433](https://www.ti.com/lit/ds/symlink/tps7a24.pdf) powers 3.3 V logic. Pull the active-low VBUS_EN_SNK and RP_3A flags up individually with 47 kΩ and feed a [SN74HCS02](https://www.ti.com/lit/ds/symlink/sn74hcs02.pdf) NOR. Its output drives active-low manual reset on a [TPS3808G01](https://www.ti.com/lit/ds/symlink/tps3808.pdf). Tie unused logic inputs. | Only two asserted flags permit release. Verify actual logic thresholds, flag validity, startup glitches, supply collapse and a stuck-low indication. A single stuck-low RP_3A could falsely authorize a default source. |
| Voltage and time qualification | Use 100 kΩ from raw VBUS to SENSE and 10 kΩ to GND. Leave CT open. Pull supervisor RESET up to the logic rail with 100 kΩ and connect to switch EN with a 1 MΩ pull-down to keep it low while unpowered. | Supervised falling threshold 4.378–4.533 V. Verify rising hysteresis separately. Release takes 12–28 ms after both conditions become valid. Verify the data sheet's POR ramp, output loading, EN leakage and discharge including a precharged output. |
| Protected path | [TPS259474LRPW §§4–7](https://www.ti.com/lit/ds/symlink/tps25947.pdf#page=4) circuit breaker with reverse blocking. Start with 1.65 kΩ ILM, open ITIMER, 2 nF dVdt and 34.4 kΩ / 10 kΩ OVLO. Set PGTH from the protected output and require PG before releasing downstream stages. Route the entire Rev D +5V input including FB4 behind this path in the comparison. | Published overcurrent row 1.8–2.2 A at the table conditions. Check threshold at 5 V including resistor spread, trip delay, pulse let-through, latch, reverse drive and short-circuit heating. A circuit breaker trips after threshold crossing and can pass a larger transient. |

The divider calculations include independent ±0.1% initial resistors, the TPS3808G01 threshold ±1.5% and ±25 nA, and TI eFuse OVLO rising 1.183–1.223 V, falling 1.076–1.116 V and ±100 nA. The proposed overvoltage trip is **5.241–5.442 V**, with return at **4.767–4.966 V**. Valid high-voltage sources could therefore be rejected or require reattachment. The small separation from the [LP5907](https://www.ti.com/lit/ds/symlink/lp5907.pdf) and [TLV62569](https://www.ti.com/lit/ds/symlink/tlv62569.pdf) 5.5 V operating ceiling cannot bound transient overshoot. Re-evaluate the raw side including the ST controller and [U20 at J1](https://www.st.com/resource/en/datasheet/usblc6-2.pdf). Protecting the switched branch leaves raw-side parts exposed.

### Expected behavior

| Condition | Hardware response to verify |
|---|---|
| No valid sink attachment, default or 1.5 A | Switch off. Keep U40 including its USB pull-up inactive. Measure the entire always-on load, leakage and initial inrush. Propose ≤1 mA steady as a design goal. Include an unpowered host, USB data line backfeed and the controller's discharge function. |
| Valid 3 A, acceptable input | Qualify both flags and voltage, complete the release delay, ramp the switch and check PG. Only then enable load stages. Keep receiver interfaces isolated until both ends are powered. |
| Attached 3 A reduced to 1.5 A or default | Assert supervisor reset, disable the switch and verify current at J1 within the reduced budget by the deadline, even during a CPU stall. Force a fresh qualification for recovery. |
| Disconnect, brownout, overvoltage or overcurrent | Remove permission. Verify the actual off timing, stored charge, restart and lack of backfeed. Test recovery separately for undervoltage and OVLO. Exercise latched overcurrent faults with deliberate recovery under supervision. Avoid repeating automatic starts into a fault. |

The [Type-C Release 2.5](https://www.usb.org/document-library/usb-type-cr-cable-and-connector-specification-release-25) attached current reduction budget is 60 ms under the conditions in [T13](usb-attach.md). A **proposed allocation** of 20 ms for valid report, 1 ms logic, 1 ms switching and 5 ms decay leaves 33 ms. The release delay above applies only on turn-on. **No verified live update bound for RP_3A was found.** A stale flag defeats the entire scheme. Require manufacturer confirmation and captures of downward transitions with and without CC traffic. Reject this controller path if it reports only at attachment or misses the deadline. Actual timing margin is unknown. Check detach rules separately.

### Supply and load steps

At 4.6 V at J1, assume a constant 45 mΩ switch, a 3.265 V digital output, 1.119 A digital load and separate steady direct loads. The 1.119 A combines the [ESP supply sizing figures](power.md) and [19 mA m1421 operating figure](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/#specs). These inputs are stress scenarios. They do not bound simultaneous radio peaks. The direct-load cases are assumptions for all remaining 5 V branches. Add raw-side consumption separately.

| Assumed U43 efficiency | Direct load | Switch current | Protected supply | Converter loss |
|---|---:|---:|---:|---:|
| 85% | 200 mA | 1.145 A | 4.548 V | 0.645 W |
| 85% | 500 mA | 1.448 A | 4.535 V | 0.645 W |
| 90% | 200 mA | 1.092 A | 4.551 V | 0.406 W |
| 90% | 500 mA | 1.395 A | 4.537 V | 0.406 W |

The 1.448 A case leaves only 52 mA below 1.5 A before other allowances. Full operation at 1.5 A remains undecided. U43's [DBV thermal table](https://www.ti.com/lit/ds/symlink/tlv62569.pdf#page=4) lists 188.2 °C/W on its reference setup. Treat the loss estimates as a reason to measure case and board temperatures at sustained load. Total converter loss includes external parts. It cannot be assigned to the IC alone.

For a nominal 1 V/ms ramp from zero to 5 V, the 8.9 µF direct capacitance draws 8.90 mA and the isolated R7/C22 branch peaks at 10.00 mA. At 5 V/ms these become 44.50 and 44.04 mA. The 2 nF control capacitor targets 1 V/ms via TI equation 4. Actual slew, residual voltage, always-on capacitors, active U6 and regulator startup are outside that calculation. Measure the complete waveform with cable resistance, bounce, rapid reconnect and load steps.

## U6 bias can change receiver performance

The [MAR-6SM+ data, pp. 2–3](https://www.minicircuits.com/WebStore/dashboardPdf?model=MAR-6SM%2B#page=2) use 16 mA, 3.5 V typical and a 3.3 mV/mA device slope at 25 °C. The example bias table starts at 6 V. Skywatch uses 5V_R → R7 → R6 → L11 → U6.3. With two nominal 47 Ω resistors, a local linearization gives approximately **1.03 mA per 100 mV** change on 5V_R.

| 5V_R | 4.40 V | 4.75 V | 5.00 V | 5.25 V |
|---|---:|---:|---:|---:|
| U6 linearized bias | 9.79 mA | 13.39 mA | 15.96 mA | 18.53 mA |

The extremes extrapolate a local slope. Verify actual DC curves, L11 resistance, temperature, component spread and the gain and compression at 21.4 MHz. Measure steady current from the R6 drop. During a ramp R7 also charges C22. Compare with a controlled 16 mA reference on a separate fixture before deciding whether a regulated bias path is worthwhile.

## U24 headroom and isolation

For a 1 A imbalance, the simple charge budget is capacitance times available voltage divided by excess current. Use the [60 °C resistor drift scenario](power.md) at both voltage corners. The 22 µF and 52.301 µF cases represent C121 alone and all nominal decoupling including FB5. Neither predicts the actual frequency-dependent impedance at U24.

| Divider | 22 µF down / up | 52.301 µF down / up |
|---|---:|---:|
| Rev D | 2.460 / 0.765 µs | 5.848 / 1.818 µs |
| 200 kΩ / 47 kΩ | 1.708 / 1.555 µs | 4.061 / 3.697 µs |

One cycle at 1.5 MHz is 0.667 µs. Include MLCC bias, ESL, ESR, interconnect, FB5, power-save operation and feedback response in measurements. Compare both dividers at U40, U41 and U24 with synchronized removal and application of load. If neither passes the 3.0 V ESP minimum and 3.3 V U24 maximum including uncertainty, compare a separate U24 regulator. Check logic thresholds and unpowered pin current before splitting rails.

Provide load isolation and controlled test access on the fixture for U24, U41, U47 and the voice branch including U6. Check serial, reset and sync paths to U24, U41 boot and serial, and voice control, I²C and I²S. R39/R40 pull SDA/SCL to the digital supply even when the voice section is disabled. Capture shutdown in both directions. [Switch CTRL](switch.md) and the C5 software restart policy must tolerate intentional loss of their rails.

## Reproduce and close

Run `python3 scripts/startup_options.py` and `uv run pytest tests/test_startup_options.py`. Add `--ngspice` to the script in the KiCad environment. A transient cross-check agreed to 0.001 mA at the ends of the three sampled passive ramps. The [calculation](../../scripts/startup_options.py) and [tests](../../tests/test_startup_options.py) check circuit identity, logic, timing arithmetic, charge and power conservation. They do not implement a controller or establish compliance.

Keep T10 and T13 open until the fixture has approved ratings, current-versus-time captures, rail and thermal margins, real USB host and cable tests, and receiver noise measurements with the final supply architecture.
