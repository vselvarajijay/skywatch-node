# T04 · Required sensitivity at 21.4 MHz

**Measure the powered U7 fixture and the preceding chain separately.** The existing poor-parts estimate spends all but **0.029 dB** of the quiet noise-figure budget before the last matching network. Another 0.03 dB of upstream noise figure in that scenario exhausts the allowance even with an ideal receiver. The typical estimate leaves much more room. T04 remains open until measured. No value below establishes a safe input limit.

## Define the measurement plane first

Use [the schematic](../images/schematic.pdf) and [pin assignments](../rf-audit/after/pin-nets.csv). The high-gain path runs from J2 through the first filter, U4, second filter, U5, U9/U10 through path, matched FL1, U6 and R8/R9/R10. **IF2 at TP4** is after that pad. The downstream fixture starts at the IF2 end of L12 and includes C24, L13, R13, C25 and powered U7.8 (AMI). Use a separate fixture. Paralleling a signal generator at TP4 on a populated board leaves the pad and U6 connected.

The proposed J2 limit is 1 µV RMS **across 50 Ω**, or −106.990 dBm of carrier power with 30% AM by a 1 kHz sine. Require 10 dB recovered audio SNR in a 3 kHz equivalent noise bandwidth. Reserving a full 1 dB for concurrent operation requires ≤0.891 µV quiet. That is a design allocation. Measure both the actual concurrent threshold and the paired change on the finished receiver.

| High-gain model | Gain to IF2 | NF to IF2 | Maximum required IF2 carrier | Equivalent RMS into 50 Ω | Illustrative RMS at AMI |
|---|---:|---:|---:|---:|---:|
| Existing typical | 22.364 dB | 4.083 dB | −88.060 dBm | 8.840 µV | 38.442 µV |
| Existing poor | 13.864 dB | 7.717 dB | −112.799 dBm | 0.512 µV | 2.228 µV |
| Typical with updated U6 at 16 mA | 22.489 dB | 4.036 dB | −87.901 dBm | 9.004 µV | 39.152 µV |
| Poor with updated U6 at 16 mA | 13.989 dB | 7.573 dB | −107.381 dBm | 0.956 µV | 4.157 µV |

A fixture threshold more negative in dBm is better. These are maximum required **standalone** thresholds for the powered fixture in quiet conditions. Simply adding gain to the antenna target would ignore noise from the stages ahead of IF2.

Use available generator power at the calibrated 50 Ω plane. The open-circuit RMS voltage of a 50 Ω source is twice its matched voltage. The AMI column uses the [passive voltage model](voice.md) with a hypothetical 7 kΩ AMI resistance and 1 pF extra at IF_HI. Its input at IF2 is about 79 − j31 Ω. The computed voltage ratio relative to matched source voltage is √(1500/50) × 10^(−2.0044/20). R13 is the physical 1.5 kΩ shunt. Do not assume the powered chip is a matched 1.5 kΩ load or convert that voltage deficit to dissipative loss. Recheck the transfer with measured impedances before interpreting pin voltage.

## Why the allocation changes so much

The [existing budget](../../scripts/radio_budget.py) uses an [ideal AM detector approximation](https://www.cet.edu.in/noticefiles/275_Comm%20Sys%20Engg.pdf#page=105) with additive white noise. For these conditions the equivalent noise-factor-one carrier is `P0 = k × 290 K × 2 × 3000 Hz × 10^(10/10) / 0.30²`, or −115.736 dBm. Call the allowed quiet carrier power at J2 `Pq`. The effective total noise-figure ceiling is `10 log10(Pq / P0)` = 7.746 dB.

For upstream linear available power gain G and noise factor F, [Friis](https://www.analog.com/en/resources/technical-articles/2017/05/09/05/55/basics-designing-digital-radio-receiver.html) gives `Ftotal = F + (Ffixture − 1) / G`. The largest tolerable fixture threshold is therefore `P0 + G × (Pq − P0 × F)` in watts. The first P0 accounts for the calibrated source noise already present in the standalone fixture test. A negative parenthesis means the upstream allocation is infeasible. Revisit filter loss, LNA gain and noise, mixer loss and the actual required reserve before adding IF gain. Coherent spurs, nonlinear demodulation, AGC changes, image folding and mismatch require separate verification.

The [Skyworks product brief](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/data-shorts/Si4732-A10-short.pdf) covers 21.4 MHz in its shortwave range. It provides no sensitivity guarantee at this IF. The old 25/35 µV receiver proxies use 26 dB SNR and 2 kHz conditions. The calculator excludes those assumptions when setting the required threshold. The old 0.947 µV poor-parts system estimate allows only about 0.47 dB degradation before reaching 1 µV.

[Mini-Circuits MAR-6SM+ data, pp. 5–7](https://www.minicircuits.com/WebStore/dashboardPdf?model=MAR-6SM%2B#page=5) provide typical gain and NF at 20 and 30 MHz. Interpolating in dB at 16 mA and 25 °C gives 21.924 dB gain and 2.123 dB NF. Include the 6.136 dB pad once, combining its thermal noise by Friis. Holding the other poor-parts assumptions fixed, the allowed IF2 threshold ranges from 0.572 µV at the 12 mA sample to 1.181 µV at 20 mA. These samples illustrate sensitivity to bias. Measure current through R6/R7, effective gain and noise with the actual coupling and L11 feed. The three samples are neither recommended operating points nor production bounds.

## Fixture decision and uncertainty

1. Verify approved input, rail and sequencing limits before powering. Characterize source noise, cable and fixture loss, actual match, instrument floor, calibration uncertainty and the loading of any probe. Use a shielded, conducted setup with a known 290 K source reference. Measure IF2 impedance under bias and de-embed to the split.
2. Replicate the [receiver settings](../../firmware/main/main/radio.cpp) with 21,400 kHz AM, ANTCAP = 1, 32.768 kHz reference and 48 kHz digital audio. [AN332 p. 94](https://www.skyworksinc.com/-/media/Skyworks/SL/documents/public/application-notes/AN332.pdf#page=94) identifies the 6 kHz channel setting. Apply the separate 3 kHz noise bandwidth on the analyzer. Hold AGC policy fixed, disable squelch and log gain and settling. Bracket 10 dB SNR in both sweep directions using pre-codec audio. Record SNR, distortion and SINAD separately.
3. Measure J2-to-IF2 signal conversion gain and input-referred noise figure with a consistent desired-sideband convention including image noise. Check both band edges, center and sweep minima. Verify source and load assumptions before combining these results. Recalculate the allowance for every case and recheck J2 end to end.
4. Enter absolute uncertainty bounds in dB. At the adverse corner use lower gain, higher upstream NF and the least sensitive measured threshold. Compare the favorable endpoints too. Overlap is inconclusive. Treat these as engineering bounds, without assigning a joint confidence level. A result below the ideal model floor requires checking calibration, effective bandwidth and the detector model.

Run `python3 scripts/if_threshold.py` and `uv run pytest tests/test_if_threshold.py`. The following **synthetic** example uses ±0.30 dB gain, ±0.20 dB NF and ±0.40 dB fixture bounds. The allowable threshold spans −88.517 to −87.617 dBm. A measured −88.0 ±0.4 dBm would be inconclusive.

```sh
python3 scripts/if_threshold.py --gain-db 22.364 --nf-db 4.083 \
  --gain-bound-db 0.30 --nf-bound-db 0.20 --if-dbm -88 --if-bound-db 0.40
```
