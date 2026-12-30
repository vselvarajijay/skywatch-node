# Remote ID and concurrent operation · Rev D review

**First decision** — keep the C5 architecture in the comparison. The C5 also holds the phone link, so its one radio takes turns. Test the scanner on a C5 development board before allocating space to another receiver. Separate failure to be on channel, weak RF performance, lost packets inside the device and a slow phone link. They call for different fixes.

## A timing problem even with perfect reception

The [C5 application](../../firmware/drone/main/main.cpp) requests eight 220 ms visits in order, cycling through 6, 149, 6, 44, 6, 1, 6, 11. This gives channel 6 half the requested 1.76 s cycle. Each other channel gets one eighth. An event on a less frequent channel can occur during the 1.54 s gap between visits.

Run `python3 scripts/scan_review.py` from the repository root. The [model](../../scripts/scan_review.py) reads the channel order and dwell from the source. The [tests](../../tests/test_scan_review.py) compare its results with direct forward replay. Each row below counts all starting phases in 1 ms steps, with one instantaneous event at time zero and subsequent events at a fixed interval. Times are from the **first event** to the first event inside a requested listening slot. The 5 s comparison window is illustrative. Event periods are test inputs, with no assumed distribution of real transmitters.

| Event interval | Channel | Opportunity by 5 s | 95th percentile | Worst wait |
|---|---|---:|---:|---:|
| 1,000 ms | 6 | 100% | 2 s | 2 s |
| 1,000 ms | Each of 1, 11, 44, 149 | 75% | 11 s | 15 s |
| 900 ms | Each of 1, 11, 44, 149 | 34.09% | 28.8 s | 30.6 s |
| 880 ms | 6 | 50% | Unbounded | Unbounded |
| 880 ms | Each of 1, 11, 44, 149 | 25% | Unbounded | Unbounded |

At 880 ms the event alternates between only two points in the 1,760 ms cycle. Three quarters of the possible starting phases on a once-per-cycle channel miss both points indefinitely. Real jitter can break that timing pattern. Software delays, BLE arbitration, channel settling and finite packet duration can also cost opportunities. The model predicts **no packet success rate or hardware sensitivity**.

**Control experiment.** Visiting each of the five channels once at 220 ms per visit shortens the cycle to 1.1 s and bounds the 880 ms case at 3.52 s. But now 60% of phases at a 550 ms interval miss indefinitely. For 1 s events on channel 6 the worst wait increases from 2 s to 9 s. Changing one fixed cycle can simply move the problem.

**Recommendation.** Compare the original schedule and equal visits with a third candidate that varies visit timing within bounds and caps each channel's revisit interval. Replay the same traces with shifted start times and realistic timing variation. Require a detection probability by a specified deadline for each broadcast type, including trials where nothing arrives. Establish these limits from the intended use cases before changing the production schedule.

## Firmware and bench checks

1. **Instrument reception first.** The [ESP-IDF 5.5.7 C5 coexistence matrix](https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32c5/api-guides/coexist.html) assigns Wi-Fi sniffer RX plus BLE scanning to C1, supported with unstable performance. The firmware requests passive BLE windows of 50 ms per 100 ms on both scan PHY configurations. Actual Wi-Fi or BLE airtime cannot be inferred from those settings. Test a strong known sequence on each channel and on BLE individually with S3 inactive. Add Wi-Fi hopping, then simultaneous BLE scanning, then a connected phone. Use a reference capture to count expected events.
2. **Count failures per channel.** The application replaces `wifi_ok` on each hop and reports roughly once per second. A later success can conceal an earlier failure. Use the [ESP-IDF Wi-Fi APIs](https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32c5/api-reference/network/esp_wifi.html) to record country and band settings, requested and actual channel, switch result and timestamps. Verify with received frame metadata and known traffic, especially on channels 44 and 149. A successful API return cannot prove listening time.
3. **Locate losses.** Count callbacks by channel and PHY, valid payloads, failed inserts into the 32-entry queue, UART reports, S3 contacts and client delivery independently. The current C5 ignores the queue insertion result and has one shared partial BLE advertisement buffer. Include interleaved long advertisements from multiple devices and incomplete fragments. The [client drop counter](../protocol.md) cannot see these upstream losses.
4. **Add the phone link.** At fixed input levels, repeat with the C5 advertising, one connected phone, sustained voice audio, aircraft traffic and USB. Stress three phones with USB separately. Compare weak on-channel reception at the same decode threshold with the S3 idle and busy. Its radio stays off, but its USB and clocks run. Also record real detection delays while hopping. Use the [portable, fixed and busy-site profiles](README.md) and repeat in the closed case.
5. **Protect tuning at public events.** [Current control](../../firmware/drone/main/phones.cpp) allows connected clients to send commands without pairing. [One tuner](../protocol.md#commands) serves everyone. Decide whether one explicitly authorized controller should tune while other clients subscribe read-only. Include simultaneous commands and reconnects in review. Leave policy and protocol changes for a separate decision.

If strong on-channel traffic fails only when BLE scanning or the phone link is active, evaluate scheduling and separate receive paths. If adding S3 activity hurts weak reception while actual airtime stays similar, isolate USB pickup and supply disturbances first. A development board can test scheduling. It cannot establish isolation in the Skywatch enclosure.

## Wiring and RF path

Reviewed [Rev D connectivity](../../hardware/parts.json), the [S3 GPIO map](../../firmware/main/main/pins.h) and [startup sequence](../../firmware/main/main/main.cpp) against the [C5 module datasheet, Tables 3-2 and 4-2 through 4-3](https://documentation.espressif.com/esp32-c5-wroom-1_wroom-1u_datasheet_en.pdf#page=15) and the [S3 module pin table](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=11).

| Signal | Rev D path | Finding |
|---|---|---|
| UART | U40.18 GPIO10 → U41.24 RX0, U41.25 TX0 → U40.19 GPIO11 | Directions agree. Each application requests 921,600 baud. Test boot noise, data integrity and recovery. |
| Boot | U40.21 GPIO13 → U41.15 GPIO28, R99 pull-up. R100 holds U41.18 GPIO27 high. | Matches SPI boot with GPIO28 high and download mode 0 with GPIO28 low and GPIO27 high. Firmware nominally holds the selected state 100 ms after enabling, against a 3 ms minimum from actual enable. Verify at the pins. |
| Enable | U40.20 GPIO12 → U41.3 EN, C93 1 µF and R98 10 kΩ to ground | S3 actively charges C93. R98 is a pull-down. Check GPIO current, EN slew, boot and reset with rail transients. Preserve the off state until S3 intentionally enables C5. |
| RF | J4 → ANT3 with shunt D22 → J5 → separate 50 Ω jumper → U41 ANT1 | The 1U module uses ANT1 by default. U41.31 is optional ANT2 and disabled by default. Keep it unconnected. Its name is unrelated to the J3 board net. Confirm the [5 cm U.FL accessory](../../hardware/README.md) at assembly. |

The [existing layout audit](../rf-audit/feedback/README.md) found an 11.327 mm front trace over In1 GND and J5 shell edges 2.726 and 1.987 mm from the nearest ground vias. Compare closer ground ties outside the J5 exclusion. Measure the assembled jumper, bends, connectors, ESD part and launch at both bands against a calibrated reference. Keep the [S3 antenna overhang](../rf-audit/README.md), including the all-layer clearance. [Espressif's layout guide](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) also calls for assessing the housing.

**D22 needs a GHz check.** [Nexperia specifies 0.40 pF typical and 0.55 pF maximum at 1 MHz, 0 V, 25 °C](https://assets.nexperia.com/documents/data-sheet/PESD5V0F1BL.pdf#page=4). Treating it as one ideal shunt capacitor between matched 50 Ω ports gives insertion loss in dB of `10 log10(1 + (π f C × 50)²)`, with Hz and farads. At 2.437 GHz these two values give 0.10 and 0.19 dB. At 5.745 GHz they give 0.53 and 0.96 dB. These estimates omit package and pad effects and are not limits at GHz frequencies. Use measured or vendor S-parameters before selecting an alternative. Preserve ESD protection. This fixed path loss is separate from the proposed 1 dB change with concurrent operation.
