# Six-layer RF and USB trace widths

*Part of the [six-layer study](README.md) from December 26, 2026. Not a current board.*

For the [six-layer trial](../../scripts/six_layer.py), keep **0.186 mm RF** and **0.197 mm USB** as starting widths. Shrinking the distance to the nearest ground plane changes both impedances. Carrying over the 0.250 mm traces from Rev D gives about 43 Ω and 77 Ω respectively in this model. Obtain a fabricator field solution before releasing any dimensions.

| Uniform section on F.Cu | Width per line | Center spacing | Gap between signals | Outer gap to GND per side | Estimated impedance |
|---|---:|---:|---:|---:|---:|
| RF antenna feeds | 0.186 mm | — | — | 0.300 mm | 49.93 Ω single-ended |
| USB differential trunk | 0.197 mm | 0.450 mm | 0.253 mm | 0.300 mm | 90.01 Ω differential |

The widths and gaps exceed the [project](../../hardware/skywatch_receiver.kicad_pro) minima of 0.150 mm for tracks and clearance. The USB pitch follows the [existing centerlines](../../scripts/usb_layout.py). These numbers describe uniform outer traces. They do not establish connector impedance, component matching, USB compliance or radio isolation.

## Stack and copper checked

The [candidate stack](../rev-d/plan.md#six-layer-starting-point) uses [PCBWay regular six-layer option 1](https://www.pcbway.com/multi-layer-laminated-structure.html) at nominal 1.6 mm, 1 oz outer and inner copper, 70% residual copper. Between L1 and L2 use 0.1195 mm of 2116 with relative permittivity 4.45. The model assumes 35 µm rectangular copper and a uniform 10 µm mask with **unconfirmed relative permittivity 3.6**. The mask covers the exposed dielectric and copper tops and sides with square corners. Air fills the rest. The coplanar ground strips are perfectly tied to the continuous reference in this model.

The trial keeps the measured RF and USB sections on L1 over L2 (In1.Cu). A mirrored L6 line over L5 (In4.Cu) has the same solution with identical geometry, coating and plane continuity. This symmetry does not qualify a layer change, buried line or via transition.

The [geometry check](../../scripts/trace_field.py) reads filled copper via [KiCad extraction](../../scripts/amplifier_geometry.py) and verifies the board SHA-256 before use. It examines the longest straight segment on each input, IF1 and IF2, plus the common span of the longest USB lines. Lengths are for those sections only.

| Section | Length, mm | Rev D samples near 0.300 mm | Trial samples near 0.300 mm |
|---|---:|---:|---:|
| J2 voice `ANT` | 6.665 | 253/267 | 253/267 |
| J3 aircraft `ANT2` | 14.775 | 501/559 | 452/559 |
| J4 Remote ID `ANT3` | 5.000 → 5.200 | 134/172 | 141/181 |
| Voice `IF1` | 7.540 | 7/302 | 9/302 |
| Voice `IF2` | 11.837 | 441/459 | 440/460 |
| `USB_DP_C` and `USB_DM_C` | 20.717 | 814/829 | 815/829 |

Board hash prefixes were `b2bd9859` for Rev D and `94645226` for the trial. The minimum sampled side gap was 0.300 mm on each section except IF1, where it changed from 0.226 to 0.258 mm. The In1.Cu ground fill covered each full projected strip, including the USB inter-trace space, with zero uncovered area at six decimal places in mm². This check only addresses the strip directly underneath. Fringing fields extend beyond it.

At intervals of at most 0.025 mm the check looks outward up to 1.5 mm from each outer edge to F.Cu ground fill, tracks, pads or via annuli. It skips samples crossing a signal land and removes via drills from both layers. Both sides must fall within 0.010 mm of the nominal gap to count in the table. This is a diagnostic threshold. Departures include ends, bends and interruptions in the nearby pour. For example, check J3 beside C94/C95 near KiCad x = 108.200 mm, y = 100.76–103.31 mm. Narrow ground strips may have significant inductance even when the nearest copper is close.

Both IF sections use 0.186 mm in the trial. At x = 146.750 mm, y = 116.27–123.81 mm, IF1 passes between components including R22, R28, L14 and C37. Its irregular surroundings prevent assigning the uniform 49.93 Ω estimate to that segment. The 7.54 mm straight section spans only about 0.41° at 21.4 MHz even with effective Dk = 4.45. Prioritize [actual IF loading and filter response](../rev-d/if-threshold.md), including pad and branch parasitics, before changing the placement to tune this gap.

## Sensitivity to assumptions

Each row changes one input except the explicit stack comparisons. Slashes show two separate runs in the same order as the input values. Width shifts preserve USB pitch. The examples use mesh refinement 5 for speed. None of the sweeps represents a guaranteed manufacturing tolerance.

| Input | RF Ω | USB differential Ω |
|---|---:|---:|
| Trial nominal, refinement 5 | 49.87 | 89.90 |
| Rev D, 0.250 mm traces, 0.1855 mm dielectric, Dk 4.74 | 52.75 | 90.15 |
| Rev D widths on six layers | 42.69 | 77.32 |
| Width shift −10 / +10 µm | 51.24 / 48.59 | 92.62 / 87.30 |
| Dielectric height 0.1095 / 0.1295 mm | 47.53 / 52.05 | 86.22 / 93.21 |
| Dielectric Dk 4.25 / 4.65 | 50.83 / 48.98 | 91.55 / 88.33 |
| Copper thickness 30 / 40 µm | 50.30 / 49.48 | 90.85 / 89.00 |
| Side gap 0.150 / 0.220 mm | 47.47 / 49.15 | 88.10 / 89.40 |
| Side gap 0.500 mm / no coplanar ground | 50.36 / 50.53 | 90.18 / 90.24 |
| No mask | 51.30 | 92.66 |
| Mask Dk 3.0 / 4.5 | 50.11 / 49.55 | 90.36 / 89.27 |
| Mask thickness 5 / 15 µm | 50.48 / 49.39 | 91.08 / 88.91 |
| USB pitch 0.400 / 0.500 mm | — | 87.41 / 91.58 |
| USB pitch 1.500 / 1.900 mm | — | 96.97 / 97.18 |

The last row extends the connector and U20 fanout pitches to hypothetical uniform lines. The real transitions are short, with lands, branches and an ESD package. They need a separate check for reflections, skew and common-mode conversion. Retain the close pair through the trunk.

## Why the fabricator needs to check these widths

For unmasked RF traces, an independent microstrip calculation agrees within 0.05 Ω. Adding grounded copper on both sides exposes a large disagreement between closed-form estimates. Compare the [existing conformal approximation](../../scripts/radio_budget.py) and [scikit-rf's grounded coplanar waveguide model](https://scikit-rf.readthedocs.io/en/latest/_modules/skrf/media/cpw.html). They use different approximations for finite copper thickness. The field solve models the copper rectangle directly.

| Unmasked section | Finite elements, refinement 8 | Fourier modes, 128 | scikit-rf 2.3.0 | Existing approximation |
|---|---:|---:|---:|---:|
| Rev D, no side ground | 55.62 Ω | — | 55.59 Ω | — |
| Trial, no side ground | 52.02 Ω | — | 51.98 Ω | — |
| Rev D, 0.300 mm side gap | 53.99 Ω | 54.02 Ω | 58.45 Ω | 49.81 Ω |
| Trial, 0.300 mm side gap | 51.36 Ω | 51.38 Ω | 57.45 Ω | 46.72 Ω |

The scikit-rf column uses the quasi-static values from Hammerstad–Jensen microstrip and metal-backed coplanar waveguide. A second field solution using Fourier modes agrees with the finite elements within 0.03 Ω for both unmasked coplanar cases. That agreement supports the numerical method for rectangular copper. Both field solutions share the underlying idealizations.

Obtain the maker's cross section and an independent field solve. Ask for actual residual copper and pressed heights, Dk versus frequency, finished top and bottom trace widths, plating, mask profile and a matched impedance coupon with time-domain reflectometry data. If the process changes, rerun the calculations and DRC.

## Numerical method and checks

The [solver](../../scripts/trace_field.py) solves ∇·(ε∇V) = 0 in two dimensions. A graded grid follows material boundaries. Each cell has two linear triangular elements. For a 1 V excitation, twice the stored energy per unit length gives capacitance. Repeat in vacuum for C₀ and with dielectric for C. From the [lossless quasi-TEM relations](https://eng.libretexts.org/Bookshelves/Electrical_Engineering/Electronics/Microwave_and_RF_Design_II_-_Transmission_Lines_%28Steer%29/03%3A_Planar_Transmission_Lines/3.05%3A_Microstrip_Transmission_Lines), L C₀ = 1/c² and Z = 1/(c √(C C₀)). The single line reflects about a symmetry plane. The odd-mode pair uses a virtual ground midway between conductors and Zdiff = 2 Zodd. The far top and side use zero normal flux.

| Refinement | RF Ω | USB differential Ω |
|---:|---:|---:|
| 4 | 49.83 | 89.81 |
| 6 | 49.90 | 89.94 |
| 8 | 49.92 | 89.99 |
| 10 | 49.93 | 90.01 |

At refinement r the first cell beside an interface is at most 0.025/r² mm. The default extent adds 5 mm beyond the outer interfaces. At refinement 8, moving those outer boundaries to 2.5 and 10 mm gives 49.95 and 49.92 Ω for RF and 89.99 Ω for USB in both cases. The script checks the final refinement step and extent changes against 0.05 Ω.

For the second solution, split the unmasked RF section into substrate, slot between copper walls and upper air. At the top and bottom of the slot use a linear potential ramp plus sine terms that vanish at the copper. Project onto cosine modes in the substrate and air, solve Laplace's equation by separation of variables in each region and minimize total energy over both sets of sine coefficients. With 32, 64 and 128 slot modes the trial gives 51.320, 51.362 and 51.381 Ω. This check bypasses the finite-element mesh and applies only to unmasked single lines.

| Analytic control | Calculated | Reference |
|---|---:|---:|
| Parallel plates, uniform dielectric | 197.00568 pF/m | 197.00568 pF/m |
| Parallel plates, equal thicknesses of dielectric and air | 72.29566 pF/m | 72.29566 pF/m |
| [Unbacked coplanar waveguide](https://eng.libretexts.org/Bookshelves/Electrical_Engineering/Electronics/Microwave_and_RF_Design_II_-_Transmission_Lines_%28Steer%29/03%253A_Planar_Transmission_Lines/3.08%253A_Co-Planar_Waveguide) in air | 20.19646 pF/m | 20.18192 pF/m |
| [Unbacked coplanar strips](https://www.ursi.org/proceedings/procGA08/papers/D05p6.pdf#page=2) in air | 214.52456 Ω | 214.67640 Ω |

The last two controls use zero thickness and elliptic integrals with modulus 0.25. Agreement within 0.08% checks the discretization and modal factors on these ideal cases. The numerical precision shown is for reproducibility. Actual uncertainty includes the stack and model differences above. This calculation omits conductor and dielectric losses, dispersion, mask openings, shielding, discontinuities and coupling to other nets. Check the J3 launch and nearby aggressors in three dimensions, then measure on hardware.

## Reproduce

Run the solver from the repository root. It checks the analytic cases, convergence and boundary sensitivity before printing the sweep. The geometry commands use already extracted boards and never refill or write copper.

```sh
uv run scripts/trace_field.py

make rf-geometry
uv run scripts/trace_field.py --geometry build/electronics/amplifiers.json \
  --board hardware/skywatch_receiver.kicad_pcb

make six-layer
uv run scripts/trace_field.py --geometry build/six-layer/amplifiers.json \
  --board build/six-layer/hardware/skywatch_receiver.kicad_pcb
```
