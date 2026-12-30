# T01 · Separate C5 timing, reception and delivery losses

**Bench software ready. No RF measurements yet.** Use an ESP32-C5 development kit with a compatible 8 MB flash configuration and accessible [native USB Serial/JTAG](https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32c5/api-guides/usb-serial-jtag-console.html). The Skywatch design gives U41 no such USB connection. This experiment can inform the radio count before layout. Repeat installed isolation and antenna tests on actual hardware.

## Build a control

From the repository root, choose one profile per run. These commands compile only.

```sh
make -f firmware/drone/bench.mk c5-bench PROFILE=wifi-149
make -f firmware/drone/bench.mk c5-bench PROFILE=ble
make -f firmware/drone/bench.mk c5-bench PROFILE=both-hop
```

Each command replaces the diagnostic image in `build/c5-bench`. Record profile, source commit, chip and kit version. The normal `make firmware-drone` builds separately in `build/drone` with diagnostics absent. UART0 carries the existing binary Skywatch records at 921600 baud in both builds. Single-radio controls intentionally report that both radios are unavailable together. Only the diagnostic build writes CSV to native USB. Both Wi-Fi monitoring and BLE scanning remain passive.

| Profile | Receiver configuration | Question |
|---|---|---|
| `wifi-1`, `wifi-6`, `wifi-11`, `wifi-44`, `wifi-149` | Fixed Wi-Fi channel, BLE disabled | Can the C5 tune each channel and recover strong reference packets? |
| `ble` | BLE alone | Are 1M and coded primary advertisements recovered? |
| `both-6` and corresponding fixed channels | Fixed Wi-Fi and BLE | What does BLE arbitration cost on-channel? |
| `wifi-hop`, `both-hop` | Production order and 220 ms requested dwell | Which events are missed during hopping? |
| `wifi-vary`, `both-vary` | Same channels with the [five-sweep experiment](scan-experiment.md) | Do persistent blind spots improve at the expense of the one-second case? |

The [application](../../firmware/drone/main/main.cpp) uses real radio callbacks, extraction, the 32-entry queue and UART writes. [Diagnostics](../../firmware/drone/main/bench.cpp) add channel queries, counters, a larger queue element and nonblocking USB writes. Compare against an uninstrumented UART capture to estimate observer effects. Configuration, BLE scan start and [Wi-Fi channel readback](https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32c5/api-reference/network/esp_wifi.html) alone cannot establish listening time.

## Exercise a known source

1. Start with no phone connected. In a controlled, shielded setup use an approved reference source and independent capture. Run one numbered test stream per link at a time to avoid ambiguous counters. Establish a strong, safe input on the kit. Preserve country restrictions. A rejected channel needs investigation.
2. Record synchronized reference packet times, channel, type and counter alongside native USB, UART and downstream logs. Use known marker packets to align clocks and bound drift and delay. Include the first and last expected event even if neither is heard. Exclude startup from the observation window. Let the queue drain before taking the final snapshot.
3. Randomize initial phase. Run one-second events and the 880 ms blind spot, then 424, 530 and 848 ms and jittered intervals. Compare fixed-channel, hopping and simultaneous scanning. Include fragmented BLE traffic from different advertisers in a separate stress trial. Repeat with a phone connected to the C5 and idle, then streaming, then with S3 USB activity. The diagnostic profiles leave the phone link out, so use the normal firmware for the phone cases. Keep antenna spacing, input level and C5 USB logging unchanged within each pair.
4. For each type and channel, measure first correct detection within five seconds of the first reference event. Count empty trials as misses. Report confidence, longest gap, and whether at least 95% meet the [proposed one-second traffic target](plan.md). Evaluate weak sensitivity separately using confirmed receive opportunities. Match decoded content against the independent capture and use the [trial scorer](reception.md).
5. If events fall outside configured visits, compare schedules and a dedicated listener. If losses appear during matched visits, investigate arbitration, the RF path and power noise. A queue or UART loss calls for a transport fix. [Espressif rates sniffer RX plus BLE scanning C1](https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32c5/api-guides/coexist.html). An external observer is needed to distinguish actual receive grants from apparent dwell.

## Check a saved native USB capture

Keep the original file. Select an uninterrupted run of complete CSV lines with at least two full status blocks. Include the initial tune if available. End after a complete status block with no subsequent delivery. The [offline reader](../../scripts/c5_capture.py) checks sequence continuity and matches UART outcomes against the counters. It reports observed totals. An intact log does not imply successful reception.

```sh
python3 scripts/c5_capture.py build/c5-run.csv
```

Every row starts with `T01,sequence,USB_rows_lost,kind`. Sequence and loss counts are cumulative. A gap, reboot or counter wrap invalidates the interval. All times use C5 microseconds since startup. Each S row is followed by F and nine C rows with the same snapshot time.

| Kind | Fields after kind, in order |
|---|---|
| H | Before channel set, after set, after readback, requested channel, requested dwell ms (zero for fixed), set result, read result, actual channel. Zero is API success. A fixed selection retries after failure and stops retuning once confirmed. |
| S | Time, profile, BLE scan start succeeded, country result, country, band result, band mode, channel result, channel. Wi-Fi calls skipped in BLE-only mode report −1. |
| F | Time, cumulative incomplete BLE reports, replacements of an unfinished buffer, buffer overflows, truncated reports. |
| C | Time, source, cumulative callbacks, extracted payloads, failed queue inserts, full UART writes accepted, UART write failures. Sources w1 through w149 use actual packet metadata. b1 and bc mean BLE 1M and coded primary PHY. w? and b? collect other values. |
| D | Callback time, time after UART write, source, link (0 BLE legacy, 1 BLE extended, 2 beacon, 3 NAN), 8-bit Remote ID counter, RSSI, full UART write accepted. BLE RSSI 127 indicates unavailable signal strength. Keep the event but exclude it from level analysis. The counter can repeat or wrap. No transmitter addresses appear on USB. |

H statistics cover all recorded attempts. Configured duration is the time from successful matching readback to the next attempt, excluding the open final visit. It includes arbitration gaps. C and F deltas cover the first to last status snapshots. Callback counters are sampled independently and can change during the snapshot. A BLE callback can be one fragment. An extracted payload passes the existing format and length checks. Verify actual content on UART. D rows omit failed queue inserts and cannot establish receipt by the S3 or phone.

## A comparison for all five Wi-Fi channels

The current eight-slot cycle visits channels 1, 11, 44 and 149 once each. Each gets at most 1/8 of the requested time. Over six instantaneous one-second broadcasts at times 0 through 5 s, the union of the six listening opportunities covers at most 6/8 of initial phases on any one of those channels. This is below the proposed 95% target even with perfect decoding. Varying dwell by whole sweeps retains this limit.

Use the diagnostic profiles `wifi-equal` and `both-equal` to test one visit each to 6, 149, 44, 1 and 11 with **1,040 ms requested per visit**. This leaves 1,020 ms after an illustrative 20 ms settling interval. The 5,200 ms cycle is intentionally different from the production cycle. With periodic one-second events it moves the event phase by 200 ms per sweep. Firmware outside the diagnostic build keeps the original schedule.

| Requested schedule | Lowest fraction with a Wi-Fi opportunity by 5 s, one-second broadcasts | Channel 6 p95 | Largest permanently missed fraction for periods 100–1,024 ms |
|---|---:|---:|---:|
| Production | 68.18% | 2 s | 77.27% |
| [Vary dwell](scan-experiment.md) | 49.29% | 4 s | 16.98% |
| Equal visits | 100% | 4 s | 0% |

The [timing script](../../scripts/scan_experiment.py) sweeps every initial millisecond with the same 20 ms guard. The clock starts at the first broadcast. Equal visits cover 96.54% by the fifth broadcast (4 s). This trades slower channel 6 detection and longer absences for better worst-channel coverage. The result is sensitive to the interval. At 1,040 ms some phases are missed indefinitely. Real tune time, jitter, BLE arbitration, collisions, decoding and delivery remain unmeasured. Compare channel 6 and tail latency before changing the production schedule or deciding how many radios to fit.

Run `make c5-review` to exercise the scoring and timing tests and compile all 17 diagnostic profiles in sequence. The model output, logs and per-profile application images are in `build/six-layer/c5/`. Application images are for identification only. Use the matching full development-kit build for a hardware test. This target does not flash a kit.
