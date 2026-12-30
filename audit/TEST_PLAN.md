# Test plan

How the audit tests the board, what each test can and cannot show, and what still has to be measured on a bench. Results are in [REPORT.md](REPORT.md).

The main question is whether the radios on this board disturb each other. Every other check supports that one.

## Run it

You need Docker, make and [uv](https://docs.astral.sh/uv/).

| Command | What it does | Time on a 10-core Mac |
|---|---|---|
| `make audit` | Tier 1: ERC, DRC, parity, BOM, RF layout, impedance, frequency plan and coexistence matrix | about 1.5 min |
| `make audit-faults` | Five injected faults and the unit tests. Run `make audit` first | 15 s |
| `make audit-image` | Builds the solver image, once | about 5 min |
| `make audit-tier2` | Tier 1, then feeds, filters, extraction and thermal | about 4 min |
| `make audit-image-palace` | Adds Palace to the image, once | about 25 min |
| `make audit-tier3` | Everything, including full-board fields | over an hour |

The summary is in `build/audit/summary.md` and every result in `build/audit/results.json`. The exit code is 1 when anything blocks. To compare with another commit, check it out elsewhere, run `make audit` there, and pass `BASE=<that folder>`.

## How a result is judged

| Status | Meaning | Blocks a merge |
|---|---|---|
| PASS | Meets the limit without assumed inputs | no |
| ASSUMED | Meets it, but an input is an assumption. Not a clean pass | no |
| INFO | Has no limit | no |
| UNPROVEN | Breaks it with the conservative assumption, meets it with the best plausible one | yes |
| FAIL | Breaks it either way | yes |
| STALE | The simulation belongs to another layout, solver setup or limit | yes |
| NOT RUN | No result | yes |

A margin that falls by more than 0.5 against main, in its own unit, also blocks, and so does a check that disappears. On GitHub, pull requests and `main` turn red only for a failure that the commit before doesn't have, a worse margin, a check that disappears, or a missing or stale result (`GATE=new`). Known failures stay in the summary as BLOCKED. A version tag turns red for every one of them, and so does `make audit` on your computer. Each result says whether it was MEASURED FROM LAYOUT, SIMULATED, CALCULATED or ASSUMED.

Limits are in `limits.yaml`. Those marked PROPOSED still need an owner's approval. To accept a failure, add its id to `waivers.yaml` with a reason, an owner and an expiry date. An expired or incomplete waiver is an error, and STALE or NOT RUN cannot be waived. The summary lists every limit, waiver and model input that differs from main.

## Tier 1, every commit

| Test | Method |
|---|---|
| ERC, DRC, parity, part numbers, BOM, generated files | The repo's own checks in KiCad 9.0.9, through `kicad-cli` and `scripts/validate.py` |
| Fabrication files | `make export` with KiBot, in its own job |
| RF rules in KiCad | `rf.kicad_dru` on a temporary copy: feed width, no vias, front layer only, 1 mm from clocks and the buck node |
| Impedance | Coplanar waveguide over ground from the width, side gap and stackup in the board file, every 0.1 mm along the RF nets |
| Ground under feeds, stitching, keepouts, antenna pitch | Polygons of the filled copper |
| Frequency plan | Harmonics of every clock, the oscillator and the regulator, and second and third order mixing, against each receive band |
| Coexistence matrix | margin = allowed at the receiver − (source level + coupling − filter rejection). In-band noise, blocking, desense, intermodulation and maximum safe input are separate rows |

Allowed noise follows from 1 dB of desense, which is 5.9 dB below the receiver's own noise. Receiver noise comes from datasheet sensitivity, or from the noise figure for voice.

## Tier 2, pull requests that touch `hardware/` or the audit

| Test | Method |
|---|---|
| Feed S-parameters | gerber2ems and openEMS on the Gerbers of each antenna feed, at two meshes |
| Filters and supply | ngspice with part tolerances, cross-checked with scikit-rf |
| Buck loop, LO to mixer coupling | FastHenry and FasterCap |
| Coarse thermal and rail drop | Elmer on an open board, and the copper's resistance |

The feed model keeps F.Cu and In1 only. In1 is solid under every feed, which tier 1 checks. With the lower planes included, their lossless cavity rang and the run never settled.

## Tier 3, nightly, on demand and before a release

| Test | Method |
|---|---|
| Antenna to antenna coupling | Method of moments, whole board, at 978, 1090 and 2402 to 2480 MHz |
| Effect of the FR4 that it leaves out | Palace, the same metal with and without FR4 on one mesh |
| Noise from the oscillator, audio clock, USB and buck traces to each antenna | The field each antenna makes on the board, by the method of moments, and what the trace picks up from it. 118 to 137 MHz and 977 to 2480 MHz |
| J3 launch cross-check | Palace (finite elements, Gmsh mesh) against openEMS on the same copper |
| Interferer on and off | GNU Radio bit errors, for the phone link's noise into 1090 MHz |
| Everything on at once | Desense for every combination of board sources, plus a phone, a transponder and a handheld |
| Tolerances | Impedance over all corners of height ±10 %, Dk ±5 %, width ±0.025 mm and copper ±20 %. ASSUMED spreads |
| Fine thermal | Elmer with the closed case and still air |
| Solver checks | See below |

### Why the antennas use the method of moments

It solves only for the current in the metal, so space needs no mesh and no walls. `mom.py` holds it. The first version used openEMS for the whole board, and checking it turned up three problems that a finer mesh could not solve:

- At 978 and 1090 MHz the S3's antenna reflects nearly everything. openEMS put slightly more than all of the power back, and matched coupling is worked out from the small remainder.
- Trace cells were 0.7 to 1.5 mm wide, and the trace is 0.19 mm above ground. Noise coupling fell by about 3 dB at each finer mesh without settling, so it read too high.
- Only the mesh was varied. In Palace, moving the absorbing walls changed some paths by 2 dB or more.

What the new method leaves out: the board's FR4, copper thickness, the ground pour beside a trace, and every part of a net except its longest straight piece on F.Cu.

Results are stored in `audit/results/` with a hash of the copper, the solver code and the limits. `make audit-tier3` solves again only what changed. **After a layout change, run `make audit-tier3` and commit `audit/results/`,** or take the files from the nightly artifact. Until then the pull request shows STALE and stays blocked.

### When a solver changes

New methods move the numbers of a board that did not change. Comparing them with the old numbers would show failures that aren't there, or hide real ones. So `audit/results/baseline.json` can hold the board from `main` solved again with the new methods. The comparison uses it only while both match: the board file on the commit it compares with, and every method. After the merge it no longer applies and can be deleted.

To make one, check out `main` in another folder, copy `audit/rfaudit/` and `scripts/audit.mk` into it, keep its own `hardware/` and `model.yaml`, and run `make audit audit-tier3-sims`. Then run `python -m rfaudit.run --tier 3 --write-baseline <file>` there and commit the file as `audit/results/baseline.json`.

## Is each solver right?

`make audit-solvers` compares each with an answer known from theory, or with a solver that works differently.

| Solver | Case | Error | Allowed |
|---|---|---|---|
| openEMS, line | Microstrip impedance | −2.16 %, last mesh step 0.65 % | 3 %, 1 % |
| openEMS, antennas | Two dipoles | +0.07 dB, last mesh step 0.04 dB | 0.5 dB, 0.2 dB |
| Method of moments, antennas | The same two dipoles | −0.01 dB, last mesh step 0.00 dB | 0.5 dB, 0.2 dB |
| Method of moments, trace | A 10 mm trace beside a 70 mm wire, against openEMS | −0.22 dB, last mesh step 0.02 dB | 0.5 dB, 0.2 dB |
| FastHenry | Bar inductance | −0.04 % | 3 % |
| FasterCap | Sphere capacitance | −0.58 % | 3 % |
| Elmer | Heated plate | 48 K, as expected | 3 % |
| ngspice | RC corner | −3.01 dB | 0.5 dB |
| Palace | J3 launch against openEMS | 0.02 dB in S21 | 0.5 dB |

## Does the audit catch faults?

`make audit-faults` breaks temporary copies of the board. The tests require that the good board passes the same check that the broken one fails.

| Fault | Caught by |
|---|---|
| J2 feed 0.40 mm wide in place of 0.25 mm | Impedance, and KiCad's own RF width rule |
| 0.6 mm slot in In1 under the J2 feed | Ground under feeds |
| FL2 removed | Filter check, and the module's input level |
| J3 moved 8 mm toward J4 | Antenna pitch. The cached coupling also goes STALE |
| 27 MHz crystal changed to 27.25 MHz | Harmonic 40 lands on 1090 MHz: frequency plan and matrix |

## Bench tests

No simulation replaces these. Do them on the first assembled board, with the antennas, cables and case you will ship. Record the firmware version and temperature.

**1. Match.** Calibrate a vector network analyzer at the end of its cable. Measure S11 at J2 (118 to 137 MHz), J3 (978 and 1090 MHz) and J4 (2.4 and 5.7 GHz) with the board receiving. Compare with the feed simulations. Then measure each antenna mounted on the board.

**2. Isolation.** With antennas fitted, measure S21 between J2, J3 and J4. Put the results in place of the simulated coupling. Expect about −10 dB from J4 to J3 and to J2 at 2.4 GHz.

**3. Phone link power.** Read the conducted Bluetooth level at J4. Firmware sets 0 dBm. Check that nothing comes from the S3's antenna.

**4. Noise at each receiver.** Terminate the receiver's connector in 50 ohm, then fit the antenna. Record the noise floor with everything off that can be off, then switch on one source at a time: the phone link, oscillator, audio clock, USB, buck under load, C5, U24. Look first at 120.0, 135.0 and 119.8 MHz, and at 978 and 1090 MHz while tuned to 118.314 and 134.314 MHz.

**5. Desense, the deciding test.** Feed each receiver a known signal through a directional coupler while its antenna stays connected. Find the level that gives 10 % packet loss for 1090, 978 and Remote ID, or 10 dB SINAD for voice. Repeat with each radio and clock on, one at a time, then all together. The difference is the desense. The limit is 1 dB with everything on.

**6. Phones against Remote ID, on one radio.** This decides whether the phone link can stay on the C5. A C5 development kit is enough. Send Remote ID at one message a second on each channel and kind of Bluetooth. Count missed messages with no phone, a phone connected, one to three phones streaming voice, and while a phone connects. Also check that voice does not stutter.

**7. Phone nearby.** Put a phone in an LTE call or upload on band 3 or 66 at 0.3, 1, 5 and 15 m while it is connected. Watch the 978 and 1090 MHz packet rate.

**8. Input levels.** At J3 and at U24's inputs, measure the 2.4 GHz level with the phone link at 0 dBm. Work out what +20 dBm would give before trying it.

**9. Rail and heat.** Probe the 3.2 V rail at U24, U40 and U41 with the C5 transmitting. Measure air temperature in the closed case after an hour.
