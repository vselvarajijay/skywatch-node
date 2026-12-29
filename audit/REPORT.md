# RF audit: Skywatch Rev D

**December 29, 2026.** Four-layer board in `hardware/`, with the fixes listed below. **Result: blocked.** One minor check fails and 46 can't be proven without measurements. The conflict at 2.4 GHz is designed out: phones now connect to the C5, and the S3's radio is off.

Numbers come from geometry, simulation and datasheets. Nothing was measured on hardware. No antenna is specified for J2, J3 or J4, so all coupling uses simple whips with 2 dBi gain, and no coexistence result can be a clean pass. This report does not say whether the board meets any regulation.

[TEST_PLAN.md](TEST_PLAN.md) explains the method, the statuses and the bench tests. The live table is `build/audit/summary.md` after `make audit`.

## Decide first

1. **Whether the phone link can stay on the C5.** It was merged on December 29 with its cost known: ten failures ended, four unproven checks added, and several margins smaller. Those four are still open, and bench test 6 decides. See finding 1.
2. **Which antennas and cables go on J2, J3 and J4.** Every coupling figure waits for this. J4's antenna now carries the phone link too, so nothing connects without it.
3. **Whether the PROPOSED limits in `limits.yaml` are right.** `approved_by` is empty. They are enforced meanwhile.

## What changed since the first audit

| First audit | Now |
|---|---|
| A phone and the S3 mixed in the aircraft amplifier, 45 to 47 dB over the limit | **Fixed.** FL4, a 1.2 GHz low-pass, sits ahead of U46. 2 to 5 dB inside the limit with a phone 1 m away. ASSUMED |
| Bluetooth on the S3 blocked Remote ID on the C5, 50 to 103 dB over the limit | **Designed out.** Phones connect to the C5. See finding 1 |
| Bluetooth power relied on a default | **Fixed.** Firmware pins it at 0 dBm, and the audit checks that |
| Ground vias up to 5.75 mm apart along J4's feed | **Fixed.** At most 2.35 mm |
| Short stretch of J3's feed off 50 ohm | **Fixed.** |
| Order package older than the board | **Fixed.** Exported again on December 29. Nothing was ordered or sent |
| Oscillator noise and audio clock marked FAIL | **Now UNPROVEN.** The first simulation read too high. See finding 2 |
| Wrong crystal frequency in `hardware/rf-review.md` | **Fixed.** |

FL4 costs noise figure in the aircraft receiver: 1.27 to 1.81 dB at 978 MHz and 1.06 to 1.69 dB at 1090 MHz. CALCULATED.

## Findings

### High

**1. One radio now serves phones and drones, and nobody has measured what that costs.** U41 through J4. UNPROVEN.

The S3's Bluetooth used to drown out the C5 by 50 to 103 dB. No filter or layout could fix that, as both used 2.4 GHz. Now the C5 holds the phones' connections and takes turns, and the S3's program contains no radio code. No board change was needed.

| What it costs | Before | Now | Status |
|---|---|---|---|
| Remote ID messages missed while the C5 serves phones | Not applicable | Unknown | UNPROVEN |
| Aircraft module inputs, if software set the chip to its +20 dBm maximum | 5 dB to spare | 4 dB short of the 6 dB margin, 1.8 dB below the assumed limit | UNPROVEN |
| Voice amplifier input, the same case | 13 dB to spare | 1.4 dB short of the 6 dB margin, 4.6 dB below the limit | UNPROVEN |
| Transmitter noise into 978 and 1090 MHz, level unknown | 75 and 63 dB over | 82 and 72 dB over | UNPROVEN |

- J4 is next to the other two antennas. At 2.4 GHz it couples to J3 at −9.3 dB, where the S3's antenna gave −17.5 dB.
- So firmware sends at **0 dBm**, not +9. At +9 dBm, a phone and the link would mix in the aircraft amplifier and miss the limit by 7 dB. At 0 dBm there are 2 dB to spare (ASSUMED). The phone link reaches less far.
- Espressif rates Wi-Fi listening together with Bluetooth as [supported but unstable](https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32c5/api-guides/coexist.html). That already held for the Bluetooth scan.
- The chip now transmits through an external antenna. Whether the module's approvals cover the antenna you choose is a question for a test lab.
- **Fix.** Run bench test 6 on a C5 development kit before ordering boards. If too many messages are missed, connect phones less often, or use USB.

**2. The noise that reaches the receivers is not known well enough.** Confidence low on level, high on frequency.

| Source | Into | Conservative | Best plausible | Status |
|---|---|---|---|---|
| Voice oscillator, harmonic 7 | 978 MHz, tuned to 118.314 MHz | 23 dB over | 13 dB under | UNPROVEN |
| Voice oscillator, harmonic 7 | 1090 MHz, tuned to 134.314 MHz | 20 dB over | 16 dB under | UNPROVEN |
| Voice oscillator, harmonic 16 | 2.4 GHz Bluetooth | 18 dB over | 18 dB under | UNPROVEN |
| Audio clock, harmonics 39 to 44 | Voice band | 39 dB over | 3 dB under | UNPROVEN |
| Audio clock, harmonic 355 | 1090 MHz | 5 dB over | 51 dB under | UNPROVEN |
| USB data, 120 and 132 MHz | Voice band | 57 dB over | 31 dB under | UNPROVEN |
| Buck | Voice band | 26 dB over | 10 dB under | UNPROVEN |
| Buck | 978 and 1090 MHz | 6 and 10 dB under | meets it | ASSUMED |
| Phone link noise outside its band | 978, 1090 MHz and voice | 72 to 82 dB over | meets it | UNPROVEN |
| Crystals: S3 at 120.0 MHz, 27 MHz at 135.0 MHz | Voice band | 82 dB over | meets it | UNPROVEN |

- The first eight rows use simulated coupling from the trace to the antenna and an assumed waveform. The coupling is now accurate for the straight trace it models. The 10 dB allowance stays, because it stands for the bends and other layers it leaves out.
- The last two rows use an allowed emission level because no source level is published. They say "unknown", not "bad".
- **Fix.** Measure before changing the layout: bench tests 4 and 5. If the audio clock is the problem, add a series resistor at the S3 end. Don't turn the oscillator's output down: the mixer needs its full drive.

**3. The aircraft module's input limit isn't published.** The two module rows in finding 1 assume 0 dBm. At the 0 dBm that firmware sets, about 16 dB is left. **Fix.** Ask ADSBee for the limit, and never raise the power setting without checking this.

### Medium

**4. Fabrication spread takes the feeds outside ±10 %.** ANT, ANT2, ANT3. CALCULATED from ASSUMED spreads: 42.7 to 57.8 ohm at the corners, 49.8 ohm nominal. **Fix.** Order impedance control with a measured coupon, as `hardware/order-template.md` already asks, and get the stackup confirmed in writing.

### Low

**5. SAW_A has 0.3 mm at the wrong impedance.** Near (111.45, 133.85), about 54 ohm, 0.002 wavelengths long. CALCULATED. Half of the short stretch that can be sampled is outside the limit, so it counts as FAIL. The gap is beside FL2's own signal pad, where ground can't go. **Fix.** Waive it, or move FL2 at the next layout change.

**6. Air in the closed case has 4.4 °C to spare.** ASSUMED: 61 °C inside at 45 °C outside, with peak heat held on. U40 allows 65. On an open board, U40 itself reaches 68 °C. **Fix.** Decide the product's temperature range, then measure.

## Coexistence matrix

Worst margin in dB. ✗ FAIL, ? UNPROVEN, ~ ASSUMED. Columns ending in `lna` and `module` are maximum safe input.

| Source | adsb_1090 | uat_978 | airband_voice | adsb_lna | adsb_1090_module | uat_978_module | c5_ble | c5_wifi_2g4 | c5_wifi_5g |
|---|---|---|---|---|---|---|---|---|---|
| phone_link_noise | ? -72 | ? -82 | ? -73 | · | · | · | · | · | · |
| phone_link | ~ +34 | ~ +34 | ? -1 | ~ +21 | ? -4 | ? -4 | · | · | · |
| lo | ? -20 | ? -23 | · | · | · | · | ? -18 | ? -10 | · |
| lo@ch44 | · | · | · | · | · | · | · | · | ? -43 |
| lo@ch149 | · | · | · | · | · | · | · | · | ? -42 |
| s3_crystal | · | · | ? -82 | · | · | · | ? -55 | ? -46 | · |
| c5_crystal | · | · | · | · | · | · | ? -68 | ? -60 | · |
| m1421_crystal | · | · | · | · | · | · | ? -61 | ? -52 | · |
| crystal_27mhz | · | · | ? -82 | · | · | · | ? -59 | ? -50 | · |
| crystal_27mhz@ch44 | · | · | · | · | · | · | · | · | ? -42 |
| crystal_27mhz@ch149 | · | · | · | · | · | · | · | · | ? -41 |
| i2s_bit_clock | ? -5 | · | ? -39 | · | · | · | · | · | · |
| usb | · | · | ? -57 | · | · | · | · | · | · |
| flash_80mhz | · | · | · | · | · | · | ? -55 | · | · |
| buck | ~ +10 | ~ +6 | ? -26 | · | · | · | · | · | · |
| phone_link+lte_66 | ~ +5 | ~ +2 | · | · | · | · | · | · | · |
| phone_link+lte_3 | ~ +5 | ~ +2 | · | · | · | · | · | · | · |
| everything | ? -65 | ? -75 | ? -79 | · | · | · | ? -63 | ? -54 | ? -41 |

**Worst pairs whose level is not a pure guess:** USB data into voice, the audio clock into voice, and the voice oscillator into 978 MHz. All use a simulated path and an assumed waveform. The generated summary ranks by margin alone, so unknown levels fill its top five.

With everything on, every receiver could still meet 1 dB of desense with the best plausible inputs. Voice has the least room, 0.3 dB.

## How accurate the simulations are

This is the numerical error of each simulation, not the error of its inputs. Unknown antennas and source levels matter far more.

| Simulation | Before | Now | Limit |
|---|---|---|---|
| Antenna coupling between meshes, 30 points | up to 3.2 dB | up to 0.07 dB | 0.2 dB |
| Two dipoles against theory | 0.07 dB | 0.01 dB | 0.5 dB |
| Trace to antenna between meshes, 12 paths | 2.8 to 9.3 dB | up to 0.17 dB | 0.2 dB |
| A small trace case against openEMS | not checked | 0.22 dB | 0.5 dB |
| LO to mixer capacitance | 2.7 % | 0.20 % | 1 % |
| Closed-case temperature rise | 1.1 % | 0.58 % | 1 % |

Every simulation now meets its accuracy limit. Two trace paths missed it at first, by up to 1 dB at 2400 MHz. The cause was a mesh fault, a cell 1e-9 mm long in J2's whip, which rounding had left there. It is fixed and tested for.

- **Antennas and traces** now use the method of moments instead of openEMS. [TEST_PLAN.md](TEST_PLAN.md) says why. With the old trace noise, every margin in finding 2 looked 8 to 17 dB worse.
- **The FR4 is left out of the antenna model.** Palace, with and without it, puts the effect at −0.9 to +0.25 dB. The model allows 1 dB.
- **openEMS and Palace** agree on the J3 launch within 0.02 dB in S21.

## What passed

- ERC, DRC, netlist parity, part numbers, BOM and generated files: no problems.
- Every RF net long enough to sample has a median impedance inside 47.5 to 52.5 ohm. USB is 90.2 ohm. All three feeds sit on solid ground with no vias.
- Voice input filters lose 3.77 dB at most over tolerance. The limit is 3.8, so there is no room.
- The 3.2 V rail is 3.119 to 3.257 V. U24 allows 3.3, so 43 mV is left. Copper drop is 5 mV.
- The phone link at 0 dBm does not block the voice or aircraft amplifiers (ASSUMED, 11 and 34 dB of margin).
- The S3's program contains no radio code, and the C5's power setting matches the model.

## Unknowns

| Unknown | Used instead | Who can answer |
|---|---|---|
| Antennas and cables at J2, J3, J4 | 2 dBi whips at the connector | You |
| C5 noise and harmonics outside its band | FCC 15.209 level as a stand-in, not a compliance claim | Bench test 4 |
| Emission level of every clock and of the buck | The same level, or a 0.5 ns edge where coupling is simulated | Bench test 4 |
| U24 maximum input and blocking | 0 dBm, the top of its decode range | ADSBee |
| Remote ID messages missed while phones are served | Not modeled | Bench test 6 |
| FL2 and FL3 rejection at 2.4 GHz, FL2 from 970 to 1075 MHz | None | Tai-Saw |
| ADL5350 leakage and intercept | Not modeled. The datasheet download timed out | Analog Devices |
| Si4732 sensitivity at 21.4 MHz | Not credited | Bench |
| Crystal inside U24 | 48 MHz assumed | ADSBee |
| Stackup tolerance | See finding 7 | PCBWay |
| Product temperature range | 45 °C outside | You |

## Risks no tool here covers

- **Noise through the supplies and ground.** Only radiated coupling is simulated. The buck can reach U46 and U5 through the rails.
- **LO leakage out of J2,** and mixing inside U5.
- **Real decoders.** ADSBee and ESP32 receivers are closed. GNU Radio shows a trend, not packet loss.
- **Connectors, cables and people.** SMA bodies, cables on the outside, the case and a hand near the board all move the coupling.
- **Nonlinear parts under strong signals:** ESD diodes and the SAW filters.
- **Assembly faults,** crystal tolerance, aging and temperature.
- **Software timing.** How often the C5 serves phones decides how many drone messages it misses. See finding 1.
- **Other people's transmitters.** In free space, a 5 W handheld should stay 4.7 m from J2 and a 500 W transponder 5.5 m from J3 to keep 6 dB below the amplifiers' limit. ASSUMED levels.

## CI

| Workflow | Runs | Machine |
|---|---|---|
| `audit.yml` tier 1 | Every pull request and push to main | GitHub |
| `audit.yml` tier 2 | Also when `hardware/` or the audit changes | GitHub, ARM64 |
| `audit-nightly.yml` tier 3 | Nightly, by hand, on version tags | GitHub ARM64, or your runner through the `AUDIT_RUNNER` variable |

- **Red means new.** On pull requests and `main`, known failures are listed but only new or worse ones fail the check. Version tags fail for all of them.
- **When a solver changes,** the board on `main` is solved again with it, so that two boards are compared and not two methods. See TEST_PLAN.md.
- **KiCad sometimes crashes** in `make generate` on GitHub. The build runs it again, at most three times in all, and only after a crash. A real error still fails at once.
- **`main` is not protected,** so a red check does not stop a merge yet. Require `tier1`, `tier2` and `outputs` in the branch settings.
- `release.yml` does not wait for the audit. It would block every release until the findings above are fixed or waived, so I left that choice to you.
- The repo is public. The self-hosted runner never gets pull requests, and forks get a job summary but no comment.
