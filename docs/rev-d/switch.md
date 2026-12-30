# T14 · Voice gain switch supply and control

**Keep T14 open.** Test a 2.2 kΩ feed and 56 kΩ shunt on a fixture alongside Rev D. This example improves the static supply margin but leaves a shutdown risk. Resolve how to hold CTRL low when its supply is absent before changing the circuit. No board changes or measurements are part of this comparison.

## Follow both nets

The [pin table](../rf-audit/after/pin-nets.csv) and [design data](../../hardware/parts.json) show two independent supplies.

- U3 supplies `3V3_R` through R25 to `SW_VDD` at U9.6 and U10.6. C35 is 100 nF to ground.
- U43 powers U40. [GPIO15 on pad 8](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=11) drives `LOW_GAIN` with R26 pulling down at the driver. R27 feeds `LOW_GAIN_F` at U9.4 and U10.4, with C36 to ground. R26 and R27 are each 10 kΩ. C36 is 10 nF.

The [application starts low](../../firmware/main/main/main.cpp) and [drives high for low gain](../../firmware/main/main/radio.cpp). This agrees with [PE4259 Tables 5 and 7](https://psemi.com/pdf/datasheets/pe4259ds.pdf#page=5). High selects pin 1 through R24, R23 and R22. Low selects pin 3 via `ATT_THRU`. During reset, GPIO15 also has a documented [typical low pulse](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf#page=18). Verify the entire boot and shutdown sequence.

## Coupled limits

[PE4259 Tables 1 and 2](https://psemi.com/pdf/datasheets/pe4259ds.pdf#page=2) specify 1.8–3.3 V operation and a DC input absolute limit of −0.3 V to VDD + 0.3 V. The 9 µA typical and 20 µA maximum supply currents apply at VDD = CTRL = 3 V. A guaranteed minimum, both-state current curves and CTRL leakage limits are missing. At [U3’s +2% corner](https://www.ti.com/lit/ds/symlink/lp5907.pdf#page=5), the pair needs **at least 14.18 µA** through [R25 at −1%](https://www.lcsc.com/product-detail/C23162.html) to keep VDD within 3.3 V. Increasing R25 alone cannot guarantee this with unknown minimum load.

Run [the model](../../scripts/switch_review.py) with `python3 scripts/switch_review.py`. It uses 3.234–3.366 V at U3 within TI’s accuracy conditions, [U43’s initial divider corners](power.md), independent ±1% resistors and an illustrative 0–40 µA combined load. With a shunt to ground, VDD = (U3 − I × Rseries) / (1 + Rseries / Rshunt). CTRL high is assumed to reach the U43 rail for the stress check. Positive headroom leaves room for error. Negative headroom flags a possible excursion.

| Feed / shunt | Switch VDD | Below 3.3 V | Below CTRL absolute ceiling | Held high¹ | Released peak¹ |
|---|---|---:|---:|---:|---:|
| Rev D 4.7 kΩ / open | 3.044–3.366 V | −66.0 mV | +86.8 mV | 62.6 µs | 0.000 V |
| 4.7 kΩ / 150 kΩ | 2.950–3.266 V | +34.3 mV | −7.5 mV | 46.7 µs | 0.000 V |
| 1 kΩ / 27 kΩ | 3.077–3.248 V | +51.9 mV | +120.0 mV | 9.3 µs | 0.839 V |
| 2.2 kΩ / 56 kΩ | 3.024–3.241 V | +58.8 mV | +66.6 mV | 20.1 µs | 0.013 V |

¹ **Ideal shutdown experiment.** Force U3’s output from nominal to zero instantaneously with nominal passives and zero switch load. Measure time to CTRL = VDD + 0.3 V if GPIO stays high, or peak CTRL − VDD if it immediately becomes high impedance. C35 discharges through the series and shunt resistances in parallel. C36 discharges through R27 + R26 in 200 µs per time constant. These calculations omit clamps, loading, regulator dynamics and parasitics. They identify risks and cannot set safe firmware delays.

[Espressif Table 6-3](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=27) characterizes a high-impedance load at 3.3 V and 25 °C. Extrapolating its 0.8/0.1 output ratios against the switch’s 0.7/0.3 thresholds gives 227 mV high and 581 mV low margin for the 2.2 kΩ trial. R26 already draws about 0.32 mA when high. Only about 22 µA combined CTRL current across [R27 at +1%](https://www.lcsc.com/product-detail/C25804.html) would consume that high margin. Confirm actual GPIO loading, temperature and supply transient behavior.

## Evidence needed

1. Capture U3, `SW_VDD`, `LOW_GAIN` and `LOW_GAIN_F` together at startup, both gain states, reset, brownout and unplug while in low gain. Include U43 in a synchronized capture. Use an isolated fixture to emulate timing before risking switch inputs. Check both CTRL absolute boundaries through power transitions and logic levels during operation.
2. If rail order cannot be guaranteed, evaluate a buffer powered by the switch rail with specified unpowered-input tolerance, power-off isolation and a defined low output during startup. Recheck load, C36 discharge and supply filtering. Compare recovered audio and interference at 21.4 MHz during gain changes.
3. Confirm [RF pin DC conditions](https://psemi.com/pdf/datasheets/pe4259ds.pdf#page=11). C17 blocks mixer bias, R22/R24 and R28 provide DC returns. Check U10.5 through L14 to FL1 in each state, including transitions. Record the disposition in [T14](review-tests.csv).
