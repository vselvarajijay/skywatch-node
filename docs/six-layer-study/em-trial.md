# J3 pad and ANT2 coupling in openEMS

*Part of the [six-layer study](README.md) from December 26, 2026. Not a current board.*

**Keep the J3 transition open for review.** Moving the reference plane closer reduced coupling in one straight section. At the connector pad the six-layer model reflected about 6% of incident power at 1090 MHz, up from about 2.5% on the four-layer control. The wide pad remains over solid ground while the outgoing trace is narrower. Treat that discontinuity as a design risk before choosing the stack or signing off the SMA footprint.

These are two separate finite-difference time-domain simulations of bare copper in a closed test fixture. Neither includes a physical SMA connector or a working receiver. Do not add their S-parameters, infer a receiver sensitivity change or use them as installed isolation.

## J3 to the far side of D21

The crop spans x 106.50–116.60 and y 93.50–100.17 mm in KiCad. Port 1 spans the 0.770 mm straight edge of the rounded J3.1 pad at (112.00, 93.50). The full pad is 1.270 × 3.200 mm. Port 2 spans the outgoing trace at (108.20, 100.17). Both are vertical 50 Ω lumped ports to In1.Cu. The crop includes both J3 ground lands, the ANT2 bends, both D21 lands, top ground and 16 grounded studs. D21 has no electrical model in this test.

| Medium mesh | Control S11 | Trial S11 | Control S21 | Trial S21 |
|---|---:|---:|---:|---:|
| 978 MHz | −17.01 dB | −13.07 dB | −0.087 dB | −0.220 dB |
| 1090 MHz | −16.10 dB | −12.20 dB | −0.108 dB | −0.270 dB |

S11 is reflected amplitude relative to incident amplitude. The reflected power fraction is `10^(S11_dB / 10)`. The conductors and dielectric are lossless here, so the S21 reduction is overwhelmingly due to reflection. The ports sit at the two cuts with no de-embedding. The dielectric and ideal ground continue past the input cut to the box wall. There is **no physical board edge, connector body, center pin, solder, mask or cable** in the model. An installed launch can differ appreciably.

For the six-layer trial at 1090 MHz, coarse, medium and fine S11 were −12.05, −12.20 and −12.01 dB. S21 was −0.280, −0.270 and −0.282 dB. On the medium mesh moving the walls out changed S11 by 0.005 dB. Reversing the drive changed transmission magnitude by 0.004 dB. The control changed from −15.86 to −16.10 dB S11 between coarse and medium.

## ANT2 beside U41 enable

The second crop spans x 106.60–110.56 and y 104.30–111.40 mm. Ports 1 and 2 are on ANT2 at x 108.20. Ports 3 and 4 are on C5_EN at x 110.35. Odd ports are at the lower y coordinate, even ports at the higher one. All are 50 Ω like the first test. The copper includes C93 and R98 lands, the branch, seven ground studs and the filled coplanar ground. C5_EN is a convenient nearby conductor identified by the [spacing review](isolation-review.md). Its real termination, loads, activity and supply noise are unknown here. Ranking active aggressors still requires their spectra and the victim budget.

| 1090 MHz medium mesh | Control | Trial |
|---|---:|---:|
| Near end S31 | −59.29 dB | −63.77 dB |
| Far end S41 | −69.82 dB | −80.47 dB |
| Through phase S21 | −17.32° | −16.74° |
| Near end S31 with wider walls | −58.29 dB | −62.88 dB |

Interpret the roughly 4.5 dB reduction in near-end coupling as a comparative result for this specific fixture. Trial S31 was −63.64, −63.77 and −63.90 dB across the three meshes. Reversing ports 1 and 3 changed the medium result by less than 0.001 dB. Increasing the box affected the much smaller far-end term more strongly. Straight-section S11 also moved substantially with mesh refinement. Use the [cross-section study](trace-field.md) and measured coupons for impedance.

Changing only the trial dielectric height by −10% and +10% gave −64.69 and −62.94 dB S31. These are stress cases, independent of the fabricator's actual tolerances. A separate run used the KiCad dielectric loss tangent 0.02 as a constant conductivity equal to 2π × 1.09 GHz × ε₀ × Dk × 0.02. At 1090 MHz S21 was −0.022 dB for the control and −0.022 dB for the trial. The conductivity conversion is specific to this frequency. Roughness, plating, conductor loss and dielectric dispersion remain untested.

## Geometry and solver checks

- The [extractor](../../scripts/field_trial_geometry.py) checks the board hash against its saved KiCad copper dump. It reads F.Cu and dielectric 1 from the native board, checks that In1.Cu covers each crop, combines tracks, pad outlines, ground fill and via lands, and rejects unexpected nets. Through vias are represented by solid perfect conductors of 0.30 mm diameter from the top copper to the reference. Layers below that ideal plane are omitted.
- The control has 35 µm copper, 0.1855 mm of dielectric at Dk 4.74 and a 0.250 mm ANT2 trace. The [six-layer trial](../rev-d/plan.md) has 35 µm copper, 0.1195 mm at Dk 4.45 and a 0.186 mm trace. C5_EN stays 0.160 mm. All results use air above the copper. The 2D width estimate separately includes a provisional coating.
- The [solver model](../../scripts/field_trial.m) uses [openEMS 0.37.0](https://github.com/thliebig/openEMS-Project/tree/v0.37.0), CSXCAD 0.7.0 and GNU Octave. A [rectangular waveguide control](https://github.com/thliebig/openEMS/blob/305df56aa7df4d2f18c687083f484a96f9a22610/matlab/Tutorials/Rect_Waveguide.m) checked TE10 over 70 mm of air-filled WR90 at 9, 10 and 11 GHz. Compared with the analytic propagation constant, maximum absolute through-phase error was below 0.132°, magnitude error below 0.001 dB and S11 below −56 dB. This checks solver units and waveguide propagation. The PCB lumped ports have separate reciprocity and mesh checks.
- Early open-boundary runs did not reach the energy criterion. They were discarded. Both reported fixtures have perfect electric conductor walls and floor. Side walls are at least 2.2 mm outside the cut, end walls 2.4 mm beyond the ports and ceiling 3.4 mm above the reference. Wider boxes add 1.04 mm laterally, 1.20 mm at each end and 1.00 mm above. Radiation and enclosure coupling cannot be inferred.
- Mesh levels use 4, 6 and 8 cells across the outgoing RF trace and 4, 5 and 6 intervals through the dielectric. The launch trial has 481,668, 954,408 and 1,833,120 cells. Small timesteps are intentional. The [review script](../../scripts/field_trial_review.m) requires the solver to reach −80 dB residual energy on PCB models and −70 dB for the guide. It checks lossless outgoing power sum within 0.001 of unity and tests reciprocity and refinement. These are numerical diagnostics.

## Reproduce and review

From the repository root with Docker, uv, curl and shasum, run

```sh
make rf-geometry six-layer
bash scripts/field_trial.sh
```

The [runner](../../scripts/field_trial.sh) downloads and verifies three pinned source archives, builds in a disposable Debian container and writes under `build/em-trial/run-*`. Each case retains the XML model, solver log, time probes and `response.csv`. The first column is frequency in Hz, followed by magnitude in dB and phase in degrees for each output port in numerical order. Directory suffixes identify mesh level and driven port. The run log records the native input hashes. The control hash began `b2bd9859e04b` and the reviewed trial hash began `946452264e5e`. Generated KiCad UUIDs may change on regeneration.

For engineering review, obtain the actual connector contact dimensions and launch guidance, final stack and finished copper profile. Include the RF pin, board edge and ground jaws, D21 package and load, mask, nearby metalwork and feed into the first device. Compare transitions with reference planes at the coax and the uniform trace. Verify calibrated VNA measurements using back-to-back launches and a matched through reference, then measure both aircraft bands under concurrent radio activity. The splitter, filters, receiver modules, shields, antenna coupling and strongest active interferer remain outside this experiment.

[Download the responses from all 21 runs](em-responses.csv). Each row holds one port at one frequency. For example, `model=triallaunch`, mesh 2, drive 1 and response 1 gives the medium-mesh input reflection. The `guide` rows are a solver control. The trial board and control hashes are in the [comparison record](proof.json). The runs used the individual extraction, build, solver and analysis steps. The combined shell wrapper has been syntax checked but has not been rerun from an empty container.
