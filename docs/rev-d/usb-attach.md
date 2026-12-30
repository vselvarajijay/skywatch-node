# T13 · USB-C attachment and changing power limits

**Recommendation.** Evaluate a VBUS-powered Type-C sink controller with hardware load control before placing the next board. Leave the current [Rev D circuit](../../hardware/parts.json) intact as a comparison. Its ADC paths look usable for steady readings. Startup loading, allowable current and rapid load shedding are still open. No port or board has been measured.

## A startup issue on both plug orientations

| J1 pin | Pull-down | Series connection | U40 pin | ADC |
|---|---|---|---|---|
| A5 · CC1 | R31, 5.1 kΩ | R91, 10 kΩ to CC1_SENSE | 39 · GPIO1 | ADC1 CH0 |
| B5 · CC2 | R32, 5.1 kΩ | R92, 10 kΩ to CC2_SENSE | 38 · GPIO2 | ADC1 CH1 |

The [module pin map](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=12) and [pin audit](../rf-audit/after/pin-nets.csv) agree. The [ESP32-S3 datasheet, table 2-2](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf#page=18) describes a low output on GPIO1 and GPIO2 during power-up, typically 60 µs. In the limiting case of an ideal low, J1 would see 5.1 kΩ in parallel with 10 kΩ, **3.344–3.411 kΩ** with component tolerance. The corresponding steady-state lower bounds in [USB Type-C release 2.5, table 4-28](https://www.usb.org/document-library/usb-type-cr-cable-and-connector-specification-release-25) are 4.08 kΩ for ±20% and 4.59 kΩ for ±10% with current detection. They apply to the total effective termination.

This calculation flags a transient to capture. Its magnitude and effect depend on output impedance, timing and source behavior. Section 4.11.1 allows transitions between Rd implementations up to tCCDebounce if the CC voltage stays within the connection band. Establish whether that applies and check the actual waveform before judging compliance. Check unpowered clamp current before VBUS, both CC voltages through U40 power-up and repeated resets. A linear shunt at a sense pad would need at least 11.36 kΩ or 40.59 kΩ, respectively, at the adverse resistor corner. Unpowered clamps can be nonlinear.

## Can the ADC distinguish current advertisements?

Run `python3 scripts/cc_review.py`. The [model](../../scripts/cc_review.py) checks both channels against the design, including additional loads. [Tests](../../tests/test_cc_review.py) recover all six example voltage endpoints in Type-C table 4-36 to the published precision using ±10% Rd. For this board use the initial ±1% ratings of [R31/R32](https://www.lcsc.com/product-detail/C23186.html) and [R91/R92](https://www.lcsc.com/product-detail/C25804.html), with internal pulls disabled.

| Source advertisement | Calculated ADC pad range | Remaining error allowance per side at midpoint to next range |
|---|---|---|
| Default | 301–568 mV | 69 mV |
| 1.5 A | 806–1088 mV | 135 mV |
| 3.0 A | 1458–1934 mV | — |

Type-C table 4-27 and §4.11.3.1.1 cover resistor sources at 4.75–5.5 V and 3.3 V ±5%, plus current sources. Include up to 250 mV of cable ground offset for resistive sources. Apply an illustrative ±50 nA through the sense path. The 10 kΩ series resistor has negligible DC drop with a high-impedance input. At each boundary subtract 50 mV from half the gap.

The [chip DC and ADC data, tables 5-4 and 5-6](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf#page=65) give digital input current and calibrated ATTEN3 results separately. The ADC test used DC, an external 100 nF capacitor, 25 °C and Wi-Fi disabled. Neither sense net has that capacitor. The digital current figure cannot bound sampling transients. Verify source settling, channel changes, temperature, calibration, Bluetooth activity, PD signaling on CC and protection leakage. Recheck CC loading and timing before adding any capacitance. Do not use these illustrative margins to authorize a load.

## Why the existing loop cannot control power alone

- At default current with USB 2.0 data, [USB-IF interoperability tests, pp. 28–30](https://usb.org/sites/default/files/3.2%20Interoperability%20Testing%20v1.03%20w%20USB%20Type-C.pdf#page=28) check 100 mA unconfigured, up to the configured descriptor limit capped at 500 mA, and 2.5 mA suspended. Check inrush separately. The Type-C §4.6.2.1 allowance for a power-only device excludes USB communication. No BC 1.2 or PD grant is assumed.
- U40 uses [fixed-function USB Serial/JTAG](https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32s3/api-guides/usb-serial-jtag-console.html). [ESP-IDF 5.5.7](https://github.com/espressif/esp-idf/blob/v5.5.7/components/esp_driver_usb_serial_jtag/include/driver/usb_serial_jtag.h) reports host start-of-frame activity via `usb_serial_jtag_is_connected()`. That flag establishes neither configuration nor granted current. Capture the descriptor and bus states during normal operation and flashing.
- For elevated Type-C current without a PD contract, monitor changes while attached. Type-C §4.5.2.3 and tables 4-32 and 4-34 specify 10–20 ms for Rp change detection without BMC idle detection and 60 ms maximum to reduce draw. Budget detection and load decay within that 60 ms. [The main task](../../firmware/main/main/main.cpp) requests 50 ms then 100 ms delays when restarting U41. Polling in its ordinary loop would leave a gap longer than the deadline. The [regulators](power.md) also start before application code. Check VBUS loss independently under §4.5.2.2.5.2.

## Compare before selecting parts

1. Test [STUSB4500L, §§2.2.8–3.4](https://www.st.com/resource/en/datasheet/stusb4500l.pdf#page=6) as a reference. It offers unpowered sink terminations, VBUS monitoring, a power-path enable and separate 1.5 A and 3 A flags. A controller would own the terminations. Leaving both existing pull-downs in parallel with internal ones would distort them. Confirm in-connection flag updates and worst-case response time with ST and by measurement. [TI TUSB320LI §7.2.1.2](https://www.ti.com/lit/ds/symlink/tusb320li.pdf#page=10) describes a single report in Attached.SNK, so its initial indication alone cannot justify ongoing draw.
2. Evaluate a current-limited startup path and separately switched receiver loads. Permit extra loads only with a valid source, sufficient budget and hardware shutdown on loss of permission. Include U40 itself in the bootstrap budget. If its boot, download or suspend current exceeds the applicable limit, gating only the receivers cannot resolve it. Verify signal isolation to unpowered devices and ensure a deliberate U41 shutdown does not trigger the firmware restart loop.
3. Exercise both plug orientations, default host, bank, 1.5 A and 3 A sources, every downward transition, suspend, reset, flash, unplug and rapid reconnect. Log source state, CC, J1 current, TP24, TP23 and all enables together. Check actual current at the deadline, including while the CPU stalls. Record calibration, descriptor, mode, margins and captures in [T13](review-tests.csv). Keep the [receiver noise comparison](acceptance.csv) in the power-path decision.
