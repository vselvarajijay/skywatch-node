# What to change before routing the receivers

**Keep the shared amplifier decision open.** Test an additional 6 dB of attenuation after each SAW on an instrumented comparison fixture, alongside passive and current paths. This gives a useful distinction. If strong wanted packets recover but 1030 MHz still disrupts both receivers, investigate selection before U46. A downstream attenuator leaves the amplifier exposed. Do not inject high levels until [allowable inputs](aircraft.md) are established.

**Start the J2 leakage test at 118 MHz tuning.** The model gives the least reverse attenuation there. Include 50–80 MHz in the stability search on both amplifiers. Prioritize the ground returns around U46 and D22 in the next layout.

These are numerical experiments on the existing circuit. There are no radio measurements on Skywatch. The acceptance [plan](plan.md) and [worksheet](review-tests.csv) remain open.

## T02–03 · Shared gain and blocking

Use [Mini-Circuits' PSA4-5043+ data](https://www.minicircuits.com/WebStore/dashboard.html?model=PSA4-5043%2B) at 3.3 V. The [calculation](../../scripts/receiver_sparams.py) uses all four complex scattering parameters, with linear real and imaginary interpolation. It solves the actual input filter and discrete splitter with the project’s [component approximations](../../scripts/simulate.py). The selected branch uses its typical in-band filter loss and a matched U24. The reflection stress case varies the other filter's input reflection through 360 phases at magnitude 0.99. This deliberately tests a sensitive case. The actual mounted SAW impedances remain unknown.

| Frequency | Matched estimate from [earlier budget](aircraft.md) | With amplifier reflections, 25 °C | Other arm reflective, 25 °C | Other arm reflective, all three device temperatures |
|---|---:|---:|---:|---:|
| 978 MHz | 10.92 dB | 11.14 dB | 10.20–12.20 dB | 9.91–12.59 dB |
| 1090 MHz | 11.00 dB | 11.24 dB | 10.48–11.97 dB | 10.19–12.14 dB |

FL4 is a fixed loss here, 0.54 dB at 978 and 0.64 dB at 1090 MHz. When it was added, the last three columns were moved by that much, not computed again from the vendor archive. Its reflections are not modeled.

These gains remain large enough to warrant a check at the module first. The [m1421's 0 dBm upper decode endpoint](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/#specs) refers back to roughly −11 dBm at J3. Do not interpret it as a damage or compression limit. The analysis cannot predict loss of packets during interrogation pulses or recovery afterward.

### How much attenuation could help?

Compare a bare module with the [matched front end](../../scripts/aircraft_review.py) including an ideal pad after the SAW. The table gives the **module noise figure at which both systems have equal input-referred noise figure**. A module with greater noise figure could benefit from that front end. With a quieter module, the added receiver chain could reduce sensitivity. This assumes the same decoder, gain mode, temperature and detection criterion. It does not predict actual decode probability.

| Post-filter pad | 978 net gain | 978 break-even module NF | 1090 net gain | 1090 break-even module NF |
|---|---:|---:|---:|---:|
| None | 10.92 dB | 1.94 dB | 11.00 dB | 1.81 dB |
| 3 dB | 7.92 dB | 2.34 dB | 8.00 dB | 2.20 dB |
| 6 dB | 4.92 dB | 3.26 dB | 5.00 dB | 3.10 dB |
| 9 dB | 1.92 dB | 6.04 dB | 2.00 dB | 5.79 dB |

In linear units, solve `Fmodule = Ffront + (Fmodule − 1)/Gfront` for Fmodule. The 6 dB case moves the modeled upper decode endpoint 6 dB while retaining about 5 dB gain. The 9 dB case demands a much noisier module to break even. Compare available fixed attenuation on an external fixture before adding any components. Record gain setting, actual power at each module port and raw valid counts with both bands active. See [input limits and waveform requirements](aircraft.md).

## T05–06 and T16 · Voice input, images and oscillator

The model cascades D4, both tuned filters, C8, C11, L4 and U4 between J2 and BPF2_OUT. Bias is at ideal RF ground. Estimate D5 as two parallel junctions at [0.81 pF typical each](https://www.diodes.com/datasheet/download/BAV99T.pdf#page=2) and repeat with 0 and 3 pF total as sensitivity trials. Package, pad, shield, trace and mixer coupling are absent. All ports at the ends of the cascade are matched. A 25 kHz tuning grid has 761 points across 118–137 MHz.

| Tuned MHz | Forward gain at 25 °C | Gain difference at image, tuned + 42.8 MHz | Reverse transfer at LO, tuned + 21.4 MHz |
|---|---:|---:|---:|
| 118.0 | 17.81 dB | 33.04 dB | −35.03 dB |
| 127.5 | 18.60 dB | 46.92 dB | −45.02 dB |
| 137.0 | 17.73 dB | 56.06 dB | −63.24 dB |

At 139.4 MHz the highest reverse transfer across all trials was −34.40 dB. A provisional −57 dBm J2 screen would leave just −22.60 dBm available at a matched BPF2_OUT reverse source before allocating any margin for other coupling. This is a budget for one path only. The actual source is a driven [U5 mixer and shared node](voice.md). Check U5 LO-to-RF isolation at the real frequency and impedance. Measure leakage directly into a terminated J2, compare lid states, and sweep aircraft reception at the [harmonic crossings](noise-checks.csv). Compare image versus wanted inputs for equal recovered audio. A front-end gain difference cannot establish receiver rejection.

## T08 · Stability and local ground

For all 311 manufacturer samples from 50 MHz to 4 GHz per temperature, apply the linear unconditional stability criterion K > 1 and |det S| < 1. See [Analog Devices on LNA stability](https://www.analog.com/en/resources/technical-articles/lownoise-amplifier-stability-concept-to-practical-considerations-part-2.html). The largest determinant magnitude was 0.659. K fell below unity at these samples.

| Device temperature | Minimum K | Affected samples, 5 MHz spacing |
|---|---:|---|
| −45 °C | 0.939 | 50–80 MHz |
| 25 °C | 0.945 | 50–75 MHz |
| 85 °C | 0.974 | 55–70 MHz |

This indicates sensitivity to source and load termination. It cannot establish oscillation in Skywatch or guarantee stability between samples. Verify actual complex terminations and supply impedance on both paths, including startup and out-of-band behavior. The vendor ZIP says TB-471+ while [the current data sheet p. 4](https://www.minicircuits.com/pdfs/PSA4-5043%2B.pdf#page=4) describes TB-653+. Confirm the reference planes. Unremoved fixture bias or coupling networks could be counted twice in this model.

![Ground copper and short direct paths at U4 and U46](amplifier-returns.svg)

The [manufacturer's layout](https://www.minicircuits.com/pcb/98-pl361.pdf) uses ten 0.013 inch ground holes on a 0.010 inch RO4350B dielectric over continuous ground. Skywatch uses a different dielectric and pad layout. Its via drill is 0.30 mm. Do not transfer the vendor trace widths or treat its via count as a universal rule.

| Pin | Direct paths within 1.5 mm | Shortest center distance | Land to via copper edge gap |
|---|---:|---:|---:|
| U4.2 | 2 | 0.930 mm | 0.107 mm |
| U4.4 | 2 | 0.909 mm | 0.117 mm |
| U46.2 | 1 | 1.134 mm | 0.550 mm |
| U46.4 | 1 | 1.200 mm | 0.650 mm |

All four ground pads have full In1 ground fill beneath them in the saved geometry. Each counted via has front ground covering a straight 0.15 mm strip from pad center to drill and its annulus intersects In1 fill. The 1.5 mm and 0.15 mm dimensions define a reproducible geometric comparison. Inductance, spreading current and shielding still require analysis of the selected layout. If U46 remains, reserve space to shorten and duplicate both returns before assigning signal routes.

## T11 and T15 · Antenna port protection

![Top copper and drill locations at the three antenna protection diodes](antenna-protection.svg)

| Port | Protector | Length along trace from SMA pad center to projected diode center | Diode signal pad center offset | Nearest direct ground via center |
|---|---|---:|---:|---:|
| J2 | D4 | 3.750 mm | 0 | 0.750 mm |
| J3 | D21 | 6.920 mm | 0 | 0.500 mm |
| J4 | D22 | 7.349 mm | 0.200 mm | No straight path by this test |

**D22 is connected.** The two near ground vias at (127.95, 98.95) and (126.40, 99.00) mm sit 0.875 and 0.943 mm from D22.2. The straight segments cross thermal relief gaps. The trace centerline runs on the edge of the signal land. Test a layout with the diode closer to J4, the signal land centered on the feed and a direct return by its ground pad. Repeat at J3. Compare loss, match and residual clamping voltage with the intended cable and enclosure.

[Nexperia pp. 3–6](https://assets.nexperia.com/documents/data-sheet/PESD5V0F1BL.pdf#page=3) specifies a 2.5 A nonrepetitive 8/20 µs pulse and up to 15 V clamp at that condition. Its 10 kV ESD test is a different waveform. Neither value establishes a system surge rating or downstream chip survival. Review shell bonding and the [discharge return](https://www.ti.com/lit/an/slva680a/slva680a.pdf), cable entry protection and exposure for each installation before outdoor use. Use a qualified lab for immunity tests. Do not assume that the [lumped D22 estimate](remote-id.md) represents the mounted part at 5 GHz.

## Reproduce the results

Download the unmodified [vendor S2P archive](https://www.minicircuits.com/pages/s-params/PSA4-5043+_S2P.zip) separately. The tool checks its SHA-256 before reading the three 3.3 V measurements. With the repository's KiCad container and uv, run

```sh
uv run scripts/receiver_sparams.py path/to/PSA4-5043+_S2P.zip
python3 scripts/aircraft_review.py
make rf-geometry
```

The S-parameter script cross-checks the cascades against direct nodal solutions at 22 points per temperature, including reflective loads and both directions through the voice front end. The 66 checks passed. They verify the equations under shared modeling assumptions. The geometry command reads the native board, checks the extraction hash and writes both diagrams under `build/electronics`.
