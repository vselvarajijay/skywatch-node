# RF audit: Skywatch Rev D

**December 28, 2026.** Four-layer board in `hardware/`, not changed by this audit. **Result: blocked.** The basic checks are clean, but the radios are not shown to coexist, and one pair can't.

Numbers come from geometry, simulation and datasheets. Nothing was measured on hardware. No antenna is specified for J2, J3 or J4, so all coupling uses upright whips with 2 dBi gain, and no coexistence result can be a clean pass. This report does not say whether the board meets any regulation.

[TEST_PLAN.md](TEST_PLAN.md) explains the method, the statuses and the bench tests. The live table is `build/audit/summary.md` after `make audit`.

## Decide first

1. **How the S3 and C5 share 2.4 GHz.** See finding 1. It can't be filtered.
2. **Which antennas and cables go on J2, J3 and J4.** Every coupling figure waits for this.
3. **Whether the PROPOSED limits in `limits.yaml` are right.** `approved_by` is empty. They are enforced meanwhile.

## Findings

### Critical

**1. Bluetooth on the S3 blocks Remote ID on the C5.** U40 to U41 through J4. SIMULATED coupling, confidence high.

| While S3 transmits at +9 dBm | At J4 | Allowed | Short by |
|---|---|---|---|
| C5 listens on the same channel | −9.8 dBm | −112.4 dBm | 103 dB |
| S3 spurious noise on other channels, 1 MHz | −62.8 dBm | −112.4 dBm | 50 dB |
| Blocking, Bluetooth receiver | −9.8 dBm | −60 dBm less 6 dB margin | 56 dB |

- The full-board simulation gives −19.8 dB from U40's antenna to J4, and moves less than 0.1 dB between the two finest meshes. A free-space estimate gave nearly the same.
- In GNU Radio, bit errors go from 0.3 % to 50 % with S3 on, a dead link. It is a simplified receiver.
- **Fix.** Both use the same band, so a filter can't separate them, and no layout gives 50 dB more isolation on this board. Share the air in time instead. Either move the phone link to the C5, so one radio schedules both, or have the S3 signal its transmit slots to the C5 and keep them short. Then judge Remote ID by missed messages at the real duty cycle, not by 1 dB of desense. Turning S3 down helps by the same number of dB, which is not enough alone.

### High

**2. A phone and the S3 mix in the aircraft amplifier.** U46 (107.65, 121.90), fed from J3. CALCULATED from the amplifier's published intercept, confidence medium.

- Twice a phone's LTE band 3 or 66 frequency minus the S3's lands on 978 and 1090 MHz. No band filter sits ahead of U46.
- With a phone at 23 dBm and 1 m, the product is 45 to 47 dB above the limit. The phone has to be 13 m away for 1090 MHz and 16 m for 978 MHz. It takes the matching phone channel, and both must transmit at once.
- **Fix.** Put a filter that passes 978 to 1090 MHz ahead of U46, with at least 16 dB of rejection at 1.7 and at 2.4 GHz. Its loss adds to the noise figure, about dB for dB. It also helps finding 3. Rev E is already reviewing this gain path in `docs/rev-e/aircraft.md`.

**3. S3 power is not set in firmware.** U40. The repo relies on the default of +9 dBm. The chip can reach +20.

- At +20 dBm the C5's input margin is 3.8 dB, under the 6 dB asked for.
- U24's 1090 and 978 MHz inputs could then see up to +11.6 dBm. Their limit is unpublished, and FL2 and FL3 have no guaranteed rejection at 2.4 GHz. UNPROVEN by 17.6 dB.
- **Fix.** Pin the lowest power that keeps the phone link. Ask the ADSBee maker for the module's maximum input.

**4. The noise that reaches the receivers is not known well enough.** See the noise table below. Confidence low on level, high on frequency.

| Source | Into | Conservative | Best plausible | Status |
|---|---|---|---|---|
| Voice oscillator, harmonic 7 | 978 MHz, tuned to 118.314 MHz | 39 dB over | 3 dB over | FAIL |
| Voice oscillator, harmonic 7 | 1090 MHz, tuned to 134.314 MHz | 37 dB over | 1 dB over | FAIL |
| Audio clock, harmonics 39 to 44 | Voice band | 49 dB over | 7 dB over | FAIL |
| USB data, 120 and 132 MHz | Voice band | 66 dB over | meets it | UNPROVEN |
| Buck | Voice band | 35 dB over | 1 dB under | UNPROVEN |
| Buck | 978 MHz | 2 dB over | meets it | UNPROVEN |
| S3 noise outside its band | 978, 1090 MHz and voice | 63 to 77 dB over | meets it | UNPROVEN |
| Crystals: S3 at 120.0 MHz, 27 MHz at 135.0 MHz | Voice band | 82 dB over | meets it | UNPROVEN |

- The first six rows use simulated coupling from the trace to the antenna and an assumed waveform. That coupling moved up to 9.3 dB between the two meshes, so the model allows 10 dB for it. The oscillator's two FAILs rest on 1 to 3 dB and could turn out either way.
- The last two rows use an allowed emission level because no source level is published. They say "unknown", not "bad".

- **Fix.** Measure before changing the layout: bench tests 4 and 5. Try the lowest Si5351 drive setting for the oscillator, and a series resistor at the S3 end of the audio clock.

**5. The order package on disk is older than the board.** `build/skywatch-receiver-rev-d-pcbway.zip` is from December 25, 11:44. J2 and J3 have since moved to the top edge and the RF tracks went from 0.30 to 0.25 mm. Nothing has been sent for fabrication yet. **Fix.** Export again after the updates, under a new revision letter, and delete the old package.

### Medium

**6. Ground vias are too far apart along the J4 feed.** Net ANT3, worst near (125.8, 97.4). MEASURED FROM LAYOUT, confidence high. The longest stretch without one is 5.75 mm. A tenth of a wavelength at 5.8 GHz is 2.39 mm. The simulated feed is still fine: S11 −18.8 dB and 0.74 dB of loss at 5745 MHz. **Fix.** Add ground vias on both sides at 2 mm or less.

**7. Fabrication spread takes the feeds outside ±10 %.** ANT, ANT2, ANT3. CALCULATED from ASSUMED spreads: 42.7 to 57.8 ohm at the corners, 49.8 ohm nominal. **Fix.** Order impedance control with a measured coupon, as `hardware/order-template.md` already asks, and get the stackup confirmed in writing.

### Low

**8. Two short RF stretches are off 50 ohm.** ANT2 at (108.2, 100.9 to 102.7), up to 55.1 ohm. SAW_A at (111.45, 133.85), 54.3 ohm. The ground pour opens beside them. They are under 0.01 wavelengths long and the J3 feed still simulates at S11 −22.4 dB. **Fix.** Close the side gap to 0.30 mm at the next layout change, or waive it.

**9. Air in the closed case has 4.4 °C to spare.** ASSUMED: 61 °C inside at 45 °C outside, with peak heat held on. U40 allows 65. **Fix.** Decide the product's temperature range, then measure.

**10. A documentation error.** `hardware/rf-review.md` item 15 says both ESP32s use 40 MHz crystals. The C5's is 48 MHz.

## Coexistence matrix

Worst margin in dB. ✗ FAIL, ? UNPROVEN, ~ ASSUMED. Columns ending in `lna` and `module` are maximum safe input.

| Source | c5_ble | c5_wifi_2g4 | c5_wifi_5g | adsb_1090 | uat_978 | airband_voice | adsb_lna | adsb_1090_module | uat_978_module |
|---|---|---|---|---|---|---|---|---|---|
| s3_ble_same_channel | ✗ -103 | ✗ -94 | · | · | · | · | · | · | · |
| s3_ble_spurs | ✗ -50 | ✗ -53 | · | · | · | · | · | · | · |
| s3_ble | ✗ -56 | ✗ -50 | ✗ -57 | ~ +11 | ~ +11 | ~ +10 | ~ +8 | ? -18 | ? -18 |
| s3_ble_noise | · | · | · | ? -63 | ? -77 | ? -73 | · | · | · |
| lo | ? -32 | ? -23 | · | ✗ -37 | ✗ -39 | · | · | · | · |
| lo@ch44 | · | · | ? -43 | · | · | · | · | · | · |
| lo@ch149 | · | · | ? -42 | · | · | · | · | · | · |
| s3_crystal | ? -55 | ? -46 | · | · | · | ? -82 | · | · | · |
| c5_crystal | ? -68 | ? -60 | · | · | · | · | · | · | · |
| m1421_crystal | ? -61 | ? -52 | · | · | · | · | · | · | · |
| crystal_27mhz | ? -59 | ? -50 | · | · | · | ? -82 | · | · | · |
| crystal_27mhz@ch44 | · | · | ? -42 | · | · | · | · | · | · |
| crystal_27mhz@ch149 | · | · | ? -41 | · | · | · | · | · | · |
| i2s_bit_clock | · | · | · | ? -11 | · | ✗ -49 | · | · | · |
| usb | · | · | · | · | · | ? -66 | · | · | · |
| flash_80mhz | ? -55 | · | · | · | · | · | · | · | · |
| buck | · | · | · | ~ +3 | ? -2 | ? -35 | · | · | · |
| s3_ble+lte_66 | · | · | · | ✗ -45 | ✗ -47 | · | · | · | · |
| s3_ble+lte_3 | · | · | · | ✗ -45 | ✗ -47 | · | · | · | · |
| everything | ✗ -63 | ✗ -55 | ? -41 | ✗ -56 | ✗ -70 | ✗ -79 | · | · | · |

**Worst five pairs that involve a real, known level:** S3 into the C5 on the same channel (Bluetooth, then Wi-Fi), S3 blocking the C5 on 5 GHz and on Bluetooth, and S3 spurs into the C5's 2.4 GHz Wi-Fi. The generated summary ranks by margin alone, so unknown crystal levels appear in its top five.

With everything on, only the C5's 5 GHz receiver could still meet 1 dB of desense with the best plausible inputs.

## Solver results that miss my accuracy limits

These count as failures and block. I did not relax the limits.

| Simulation | Misses | Does it change a verdict? |
|---|---|---|
| Antenna coupling, 12 of 30 points | 0.2 dB between meshes. Most move 0.2 to 1 dB, and S3 to J2 at 2402 MHz moves 3.2 dB in a deep null | No. The S3 to C5 path at 2.4 GHz meets it |
| Trace to antenna, all 12 paths | 0.2 dB. They move 2.8 to 9.3 dB | It could, for the oscillator rows above |
| LO to mixer capacitance, 5.5 fF | 1 %. It moves 2.7 % | No limit depends on it |
| Closed-case temperature | 1 %. It moves 1.1 % | No |

## What passed

- ERC, DRC, netlist parity, part numbers, BOM and generated files: no problems.
- All 10 RF nets long enough to sample have a median impedance inside 47.5 to 52.5 ohm. USB is 90.2 ohm. All three feeds sit on solid ground with no vias.
- Voice input filters lose 3.77 dB at most over tolerance. The limit is 3.8, so there is no room.
- The 3.2 V rail is 3.119 to 3.257 V. U24 allows 3.3, so 43 mV is left. Copper drop is 5 mV.
- Palace and openEMS agree on the J3 launch within 0.02 dB in S21. S11 is about −15 dB.
- S3 at +9 dBm does not block the voice or aircraft amplifiers (ASSUMED, 10 to 11 dB of margin).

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

- **`main` is not protected,** so a red check does not stop a merge yet. Require `tier1`, `tier2` and `outputs` in the branch settings.
- `release.yml` does not wait for the audit. It would block every release until the findings above are fixed or waived, so I left that choice to you.
- The repo is public. The self-hosted runner never gets pull requests, and forks get a job summary but no comment.
