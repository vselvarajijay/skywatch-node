# RF audit: Skywatch Rev D

**December 29, 2026.** Four-layer board in `hardware/`, after the fixes listed below. **Result: blocked.** The basic checks are clean. The radios still can't all run at once, because one pair shares a band.

Numbers come from geometry, simulation and datasheets. Nothing was measured on hardware. No antenna is specified for J2, J3 or J4, so all coupling uses simple whips with 2 dBi gain, and no coexistence result can be a clean pass. This report does not say whether the board meets any regulation.

[TEST_PLAN.md](TEST_PLAN.md) explains the method, the statuses and the bench tests. The live table is `build/audit/summary.md` after `make audit`.

## Decide first

1. **How the S3 and C5 share 2.4 GHz.** See finding 1. It can't be filtered, and it is the only thing the audit shows to be broken.
2. **Which antennas and cables go on J2, J3 and J4.** Every coupling figure waits for this.
3. **Whether the PROPOSED limits in `limits.yaml` are right.** `approved_by` is empty. They are enforced meanwhile.

## What changed since the first audit

| First audit | Now |
|---|---|
| A phone and the S3 mixed in the aircraft amplifier, 45 to 47 dB over the limit | **Fixed.** FL4, a 1.2 GHz low-pass, sits ahead of U46. 2 to 5 dB inside the limit with a phone 1 m away. ASSUMED |
| S3 power relied on a default | **Fixed.** Firmware pins Bluetooth at +9 dBm. The aircraft module's inputs have 5 dB to spare even at +20 dBm. ASSUMED |
| Ground vias up to 5.75 mm apart along J4's feed | **Fixed.** At most 2.35 mm |
| Short stretch of J3's feed off 50 ohm | **Fixed.** |
| Order package older than the board | **Fixed.** Exported again on December 29. Nothing was ordered or sent |
| Oscillator noise and audio clock marked FAIL | **Now UNPROVEN.** The first simulation read too high. See finding 2 |
| Wrong crystal frequency in `hardware/rf-review.md` | **Fixed.** |

FL4 costs noise figure in the aircraft receiver: 1.27 to 1.81 dB at 978 MHz and 1.06 to 1.69 dB at 1090 MHz. CALCULATED.

## Findings

### Critical

**1. Bluetooth on the S3 blocks Remote ID on the C5.** U40 to U41 through J4. SIMULATED coupling, confidence high.

| While S3 transmits at +9 dBm | At J4 | Allowed | Short by |
|---|---|---|---|
| C5 listens on the same channel | −9.1 dBm | −112.4 dBm | 103 dB |
| S3 spurious noise on other channels, 1 MHz | −62.1 dBm | −112.4 dBm | 50 dB |
| Blocking, Bluetooth receiver | −9.1 dBm | −60 dBm less 6 dB margin | 57 dB |

- The simulation gives −18.4 to −19.4 dB from U40's antenna to J4. It moves 0.01 dB between meshes.
- In GNU Radio, bit errors go from 0.3 % to 50 % with S3 on, a dead link. It is a simplified receiver.
- **Fix.** Both use the same band, so a filter can't separate them, and no layout gives 50 dB more isolation on this board. Share the air in time instead. Either move the phone link to the C5, so one radio schedules both, or have the S3 signal its transmit slots to the C5 and keep them short. Then judge Remote ID by missed messages at the real duty cycle, not by 1 dB of desense. Turning S3 down helps by the same number of dB, which is not enough alone.

### High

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
| S3 noise outside its band | 978, 1090 MHz and voice | 63 to 75 dB over | meets it | UNPROVEN |
| Crystals: S3 at 120.0 MHz, 27 MHz at 135.0 MHz | Voice band | 82 dB over | meets it | UNPROVEN |

- The first eight rows use simulated coupling from the trace to the antenna and an assumed waveform. The coupling is now accurate for the straight trace it models. The 10 dB allowance stays, because it stands for the bends and other layers it leaves out.
- The last two rows use an allowed emission level because no source level is published. They say "unknown", not "bad".
- **Fix.** Measure before changing the layout: bench tests 4 and 5. If the audio clock is the problem, add a series resistor at the S3 end. Don't turn the oscillator's output down: the mixer needs its full drive.

**3. The C5's input margin depends on the S3's firmware.** At the +20 dBm the chip can reach, 3.1 dB is left of the 6 dB asked for. UNPROVEN. At the +9 dBm that firmware sets, it is 14 dB. **Fix.** Keep the setting, or a lower one that still holds the phone link.

### Medium

**4. Fabrication spread takes the feeds outside ±10 %.** ANT, ANT2, ANT3. CALCULATED from ASSUMED spreads: 42.7 to 57.8 ohm at the corners, 49.8 ohm nominal. **Fix.** Order impedance control with a measured coupon, as `hardware/order-template.md` already asks, and get the stackup confirmed in writing.

### Low

**5. SAW_A has 0.3 mm at the wrong impedance.** Near (111.45, 133.85), about 54 ohm, 0.002 wavelengths long. CALCULATED. Half of the short stretch that can be sampled is outside the limit, so it counts as FAIL. The gap is beside FL2's own signal pad, where ground can't go. **Fix.** Waive it, or move FL2 at the next layout change.

**6. Air in the closed case has 4.4 °C to spare.** ASSUMED: 61 °C inside at 45 °C outside, with peak heat held on. U40 allows 65. On an open board, U40 itself reaches 68 °C. **Fix.** Decide the product's temperature range, then measure.

## Coexistence matrix

Worst margin in dB. ✗ FAIL, ? UNPROVEN, ~ ASSUMED. Columns ending in `lna` and `module` are maximum safe input.

| Source | c5_ble | c5_wifi_2g4 | c5_wifi_5g | adsb_1090 | uat_978 | airband_voice | adsb_lna | adsb_1090_module | uat_978_module |
|---|---|---|---|---|---|---|---|---|---|
| s3_ble_same_channel | ✗ -103 | ✗ -95 | · | · | · | · | · | · | · |
| s3_ble_spurs | ✗ -50 | ✗ -54 | · | · | · | · | · | · | · |
| s3_ble | ✗ -57 | ✗ -51 | ✗ -57 | ~ +34 | ~ +34 | ~ +13 | ~ +31 | ~ +5 | ~ +5 |
| s3_ble_noise | · | · | · | ? -63 | ? -75 | ? -73 | · | · | · |
| lo | ? -18 | ? -10 | · | ? -20 | ? -23 | · | · | · | · |
| lo@ch44 | · | · | ? -43 | · | · | · | · | · | · |
| lo@ch149 | · | · | ? -42 | · | · | · | · | · | · |
| s3_crystal | ? -55 | ? -46 | · | · | · | ? -82 | · | · | · |
| c5_crystal | ? -68 | ? -60 | · | · | · | · | · | · | · |
| m1421_crystal | ? -61 | ? -52 | · | · | · | · | · | · | · |
| crystal_27mhz | ? -59 | ? -50 | · | · | · | ? -82 | · | · | · |
| crystal_27mhz@ch44 | · | · | ? -42 | · | · | · | · | · | · |
| crystal_27mhz@ch149 | · | · | ? -41 | · | · | · | · | · | · |
| i2s_bit_clock | · | · | · | ? -5 | · | ? -39 | · | · | · |
| usb | · | · | · | · | · | ? -57 | · | · | · |
| flash_80mhz | ? -55 | · | · | · | · | · | · | · | · |
| buck | · | · | · | ~ +10 | ~ +6 | ? -26 | · | · | · |
| s3_ble+lte_66 | · | · | · | ~ +5 | ~ +2 | · | · | · | · |
| s3_ble+lte_3 | · | · | · | ~ +5 | ~ +2 | · | · | · | · |
| everything | ✗ -63 | ✗ -55 | ? -41 | ? -56 | ? -68 | ? -79 | · | · | · |

**Worst pairs that involve a real, known level:** S3 into the C5 on the same channel (Bluetooth, then Wi-Fi), S3 blocking the C5 on 5 GHz and on Bluetooth, and S3 spurs into the C5's 2.4 GHz Wi-Fi. The generated summary ranks by margin alone, so unknown crystal levels appear in its top five.

With everything on, every receiver except the C5 at 2.4 GHz could still meet 1 dB of desense with the best plausible inputs. Voice has the least room, 0.3 dB.

## How accurate the simulations are

This is the numerical error of each simulation, not the error of its inputs. Unknown antennas and source levels matter far more.

| Simulation | Before | Now | Limit |
|---|---|---|---|
| Antenna coupling between meshes, 30 points | up to 3.2 dB | up to 0.08 dB | 0.2 dB |
| Two dipoles against theory | 0.07 dB | 0.01 dB | 0.5 dB |
| Trace to antenna between meshes, 12 paths | 2.8 to 9.3 dB | up to 0.17 dB on ten paths | 0.2 dB |
| A small trace case against openEMS | not checked | 0.22 dB | 0.5 dB |
| LO to mixer capacitance | 2.7 % | 0.20 % | 1 % |
| Closed-case temperature rise | 1.1 % | 0.58 % | 1 % |

**Two trace paths still miss the limit and count as failures:** the audio clock to J2 by 1.03 dB and USB to J3 by 0.25 dB. Both happen at 2400 MHz, where the two paths are weak and no receiver on that connector listens. I did not relax the limit.

- **Antennas and traces** now use the method of moments instead of openEMS. [TEST_PLAN.md](TEST_PLAN.md) says why. With the old trace noise, every margin in finding 2 looked 8 to 17 dB worse.
- **The FR4 is left out of the antenna model.** Palace, with and without it, puts the effect at −0.9 to +0.25 dB. The model allows 1 dB.
- **openEMS and Palace** agree on the J3 launch within 0.02 dB in S21.

## What passed

- ERC, DRC, netlist parity, part numbers, BOM and generated files: no problems.
- Every RF net long enough to sample has a median impedance inside 47.5 to 52.5 ohm. USB is 90.2 ohm. All three feeds sit on solid ground with no vias.
- Voice input filters lose 3.77 dB at most over tolerance. The limit is 3.8, so there is no room.
- The 3.2 V rail is 3.119 to 3.257 V. U24 allows 3.3, so 43 mV is left. Copper drop is 5 mV.
- S3 at +9 dBm does not block the voice or aircraft amplifiers (ASSUMED, 17 and 34 dB of margin).

## Unknowns

| Unknown | Used instead | Who can answer |
|---|---|---|
| Antennas and cables at J2, J3, J4 | 2 dBi whips at the connector | You |
| S3 noise and harmonics outside its band | FCC 15.209 level as a stand-in, not a compliance claim | Bench test 4 |
| Emission level of every clock and of the buck | The same level, or a 0.5 ns edge where coupling is simulated | Bench test 4 |
| U24 maximum input and blocking | 0 dBm, the top of its decode range | ADSBee |
| C5 blocking inside the band | Sensitivity and adjacent-channel figures | Espressif, bench test 6 |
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
- **Software timing.** How often the S3 really transmits decides how bad finding 1 is in use.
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
