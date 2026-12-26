# USB-C and power · Rev D evidence for Rev E

**Keep input power and the shared rail open for review.** The connector has two current-advertisement sense paths but the firmware does not use them. The input capacitance check passes. It covers only one part of startup.

The [parts and connections](../../hardware/parts.json) match the archived [pin table](../rf-audit/after/pin-nets.csv). Run `python3 scripts/power_review.py` for the [calculation](../../scripts/power_review.py) and `make simulate` for the existing circuit tests. These are analytical estimates and passive simulations. No scope captures, measured loads or thermal results exist.

## 1 · Identify the source before enabling high loads

The [USB-C attachment study](usb-attach.md) checks both channels, startup loading and response to changes in available current. For the next comparison, evaluate load control that can respond even when U40 is starting or stalled.

J1 has separate R31 and R32 pull-downs of 5.1 kΩ. R91 and R92 connect the two CC lines to U40 through 10 kΩ. The existing nominal 5 V simulations give 0.417, 0.940 and 1.686 V for the three source resistor cases on CC1. [The firmware pin test](../../tests/test_firmware_matches_board.py) explicitly lists both CC inputs as unused. [The application](../../firmware/main/main/main.cpp) starts the receivers without an advertised-current policy. U43, U3 and U47 enable directly from their input supplies, before software can act.

- For USB 2.0 host power, distinguish pre-configuration, configured and suspend limits. Check the USB Serial/JTAG configuration descriptor on actual hardware. Do not assume a computer port grants 500 mA on attachment. See [Analog Devices on USB power and inrush](https://www.analog.com/en/resources/technical-articles/2022/07/16/09/15/usb-battery-charging-overview--maxim-integrated.html).
- For higher Type-C current, [USB Type-C Release 2.5](https://www.usb.org/document-library/usb-type-cr-cable-and-connector-specification-release-25) requires a sink relying on the extra current to follow the advertisement. Exercise CC1 and CC2, cable reversal, changes after attachment, detach and recovery. Check ADC accuracy, source impedance and unpowered pin behavior before relying on this divider.
- [S3 Table 6-2](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=27) and [C5 Table 6-2](https://documentation.espressif.com/esp32-c5-wroom-1_wroom-1u_datasheet_en.pdf#page=32) list external supply capabilities of 0.5 and 0.6 A respectively. If both drew these amounts together at 3.188 V, an ideal converter would take 0.701 A at 5 V before the other loads. These are supply sizing figures. Capture actual time-aligned currents before deciding the minimum port rating.
- U20 is a [USBLC6-2SC6](https://www.st.com/resource/en/datasheet/usblc6-2.pdf). Its data line and VBUS ESD paths do not control inrush, protect the CC pins or disconnect sustained overvoltage. Check its return path and residual voltage at U40. Review a protected current-limited input with controlled startup and hardware load gating if the unconfigured load exceeds the port budget.

## 2 · Measure the entire startup event

| Group | Desk check | Remaining uncertainty |
|---|---|---|
| C120, C108, C32 and C33 | 8.9 µF across VBUS including FB4, 9.79 µF at +10%. An ideal 5 V step would store 44.5 µC at nominal values. | Tolerance, bias, cable impedance, plug bounce and actual rise time. |
| R7 and C22 on the U6 bias branch | With a 5 V step and the downstream load removed, 47 Ω and 10 µF give 106.4 mA initially and 44.0 µC in the first millisecond. | C22 is behind R7. Treat it separately from directly attached capacitance. Include R6, U6 and the source waveform in a hardware test. |
| U43 digital output | 42.2 µF directly on the rail, 52.301 µF including FB5. With nominal parts and the [TLV62569DBV's typical 800 µs soft start](https://www.ti.com/lit/ds/symlink/tlv62569.pdf#page=4), charging the latter to 3.188 V averages 208 mA **at the output**. | Actual effective capacitance, switching dynamics, boot load and regulator efficiency. |

These currents occur at different nodes and times. Adding them or summing all stored charge would not establish a USB compliance result. Capture the current at J1, VBUS at TP24, the digital rail at TP23 and startup enables on the same time base. Evaluate the applicable [USB-IF electrical tests](https://www.usb.org/document-library/usbet20) for the source mode. Compare bank, computer and adapter, cold plug and hot reconnect.

## 3 · Establish voltage margins at the loads

U43 uses R115 = 220 kΩ and R116 = 51 kΩ. With the 0.588–0.612 V feedback specification and ±0.1% initial resistor tolerance, the output model spans **3.1194–3.2573 V**. [U24](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/) takes 1.8–3.3 V. The ESP modules take 3.0–3.6 V. The shared output leaves only 42.7 mV at the high end before ripple and overshoot. A sensitivity case with opposite 25 ppm/°C drift over a 60 °C change leaves 34.8 mV. This temperature change is a test assumption. It does not establish a product temperature rating.

Measure at U40, U41, and both sides of FB5 during load application and removal, sleep, flashing and resets. Check for back-powering through signal pins during rail sequencing. Compare centering the divider versus separating U24's supply only after the droop and overshoot budgets are known. Confirm logic levels in any split-supply option. Verify L33 saturation and heating, actual MLCC bias curves and [TI's permitted LC combinations and layout](https://www.ti.com/lit/ds/symlink/tlv62569.pdf#page=9).

[LP5907 requirements](https://www.ti.com/lit/ds/symlink/lp5907.pdf#page=15) include effective capacitance above 0.7 µF, a 10 µF output range ceiling and ESR guidance. U47 has 2.001 µF nominal at its output. U3 has 1.1 µF directly and 13.401 µF counting branches behind FB1–FB3. The beads have frequency-dependent impedance. A nominal sum cannot establish loop stability. Measure U3 startup, ringing and load response with all branches, including C19. Verify the [separate switch-supply limit](voice.md) at U9 and U10 over current and temperature.

**Design decision** — the first routing trial retained the original copper. The [follow-up study](rail-study.md) changes one boundary to test GND coverage. Confirm protection, startup control and rail architecture before committing to the final plane and divider. A clean DRC result cannot resolve these questions.

## 4 · Compare U43 divider options on a fixture

Retain the fitted 220 kΩ / 51 kΩ pair for comparison. Test a [200 kΩ upper](https://www.yageogroup.com/component-documentation/download/specsheet/RT0603BRD07200KL) and [47 kΩ lower](https://www.digikey.com/en/products/detail/yageo/RT0603BRD0747KL/1072543) on evaluation hardware before considering an independent U24 supply. Both example parts have 0.1% initial tolerance and 25 ppm/°C coefficients. No substitutions were made.

| Resistors | Nominal | Calculated initial range | Down / up margin with 60 °C resistor drift scenario |
|---|---:|---:|---:|
| 220 kΩ / 51 kΩ | 3.188 V | 3.1194–3.2573 V | 111.8 / 34.8 mV |
| 200 kΩ / 47 kΩ | 3.153 V | 3.0851–3.2215 V | 77.6 / 70.7 mV |

The second pair gives U24 more room at light load while reducing the ESP modules’ tolerance to droop. [TI §6.5](https://www.ti.com/lit/ds/symlink/tlv62569.pdf#page=4) lists the feedback corners with default test conditions of 5 V and 25 °C. The drift calculation varies the two resistors. It does not establish the converter’s full-temperature accuracy. [TI §7.3.1](https://www.ti.com/lit/ds/symlink/tlv62569.pdf#page=6) describes a voltage rise in power save mode. Check ripple and load release at U24 and minimum voltage at the ESP pins during simultaneous activity. Review the [switch control levels](switch.md) again if U43 changes. A separate U24 rail would require checking logic levels, reset and current into unpowered pins.

## 5 · Resolve the bill of materials before freezing the converter

- **L33 manufacturer mismatch.** The [parts list](../../hardware/parts-list.csv) names Coilank. [LCSC C5832372](https://www.lcsc.com/product-detail/C5832372.html) and the [Cjiang FTC table, p. 12](https://atta.szlcsc.com/upload/public/pdf/source/20231019/B5E0F432965A5C2228E278E158E2A8B1.pdf#page=12) identify Cjiang for FTC252012S2R2MBCA. Confirm manufacturer, pad dimensions and hot inductance versus current. The 3.8 and 3.3 A saturation figures need clarification of the guaranteed minimum.
- **C121 lifecycle.** [Samsung marks CL21A226MAQNNNE as NRND](https://product.samsungsem.com/mlcc/CL21A226MAQNNN.do). Confirm availability for the prototype and qualify any replacement for effective capacitance, ESR, temperature, footprint and noise before adopting it.
- **Output filter.** [TI Table 4 and equation 3](https://www.ti.com/lit/ds/symlink/tlv62569.pdf#page=9) support 2.2 µH with 22 µF in the applicable voltage row. Using 1.5 MHz and a static 2 A load gives a calculated 2.175 A peak at nominal values. At 5.5 V input, 3.1194 V output and 1.54 µH, the estimate rises to 2.292 A. TI’s additional 20–30% implies 2.75–2.98 A in that example. This screen excludes startup, current limiting, thermal effects and switching frequency spread. Check the actual response with C121 at bias, remote decouplers and FB5 present. Do not treat all 52.301 µF as a single local capacitor.
