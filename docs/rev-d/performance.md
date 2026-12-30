# Rev D · Choose the design by reception

**The priority is dependable simultaneous reception and delivery.** Compare designs on the weakest receiver in the hardest intended conditions. Keep the 64 × 88 mm four-layer [routing trial](rail-study.md) as a control. Allow more space, layers or separate radio paths where they improve measured performance. There is no target for reducing board area.

**Evidence status** · The circuit and layout are available for inspection. We have simulations and host tests. We have no measured Skywatch sensitivity, interference, field range or phone throughput. No ranking of the radios by risk is established.

## Experiments that affect placement

Follow the [electronics-first plan](plan.md). Run the development kit comparison in parallel with the J3, USB and switch work.

| Question | What we know | Experiment that changes the design |
|---|---|---|
| Can U41 hear Remote ID while it serves phones? | The [C5](../../firmware/drone/main/main.cpp) visits five Wi-Fi channels and requests BLE scans. [Espressif’s coexistence table](https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32c5/api-guides/coexist.html) flags Wi-Fi sniffer RX alongside BLE scanning as unstable. The same radio now also holds the phone link, which takes listening time. The S3's radio is off. | Test a strong known sequence on a fixed channel, then with hopping, then with BLE scanning added. Repeat with no phone, a phone connected and idle, and a phone streaming. Log actual receive opportunities. If strong packets disappear when U41 is off-channel, compare a different schedule and dedicated radios. If weak on-channel sensitivity falls with S3 USB or serial traffic, investigate supply and trace coupling. |
| Does the aircraft amplifier help at a busy site? | U46 precedes both narrow filters. The [input model](aircraft.md) gives only 0.82 dB nominal attenuation at 1030 MHz. The modeled alternative with a splitter and filters before separate amplifiers costs sensitivity. Neither calculation predicts packet counts. | Compare the passive reference, shared amplifier and selective front end. Hold a weak signal on each band in turn, add strong traffic on the other and test pulsed blocking and recovery. Use calibrated inputs and decoder counts. The [configured CSBEE reports](../../firmware/core/adsbee.cpp) aggregate aircraft and cannot establish packet loss. |
| Does airband tuning spoil aircraft reception, or digital activity spoil voice? | The seventh harmonic of the high-side oscillator crosses 978 and 1090 MHz near 118.3143 and 134.3143 MHz voice tuning. Frequency coincidence alone gives no emission level. | Check [33 tuning conditions](noise-checks.csv), including adjacent settings, at fixed weak aircraft inputs. Measure recovered AM audio as USB, BLE, clock and converter activity change. Track any spur with the tuning frequency. Compare lid, clock routing and supply changes separately. |
| Can the phone keep up even when reception is good? | The [host workload](../../firmware/host/test_busy_site.cpp) can lose reports while delivering every audio frame. | Count packets at the receiver, S3, UART, C5, USB and phone separately. Compare one phone with three. Verify actual BLE parameters and playback during RF measurements. |

Run scheduling and delivery tests on evaluation hardware first. Resolve [startup and rail limits](power.md) and [voice switch sequencing](switch.md) before choosing a prototype circuit. A known-good receiver or evaluation fixture provides an independent comparison without requiring a build of the current board.

## Which layout merits a prototype?

Use the existing four-layer board as a control. Develop the [six-layer PCBWay candidate](plan.md) with two continuous ground references first. Reopen the four-layer choice if cost, process or measured performance warrants it. Hold circuit, antenna feeds and test conditions fixed when comparing placement or stack. Use the fabricator’s actual stack and recompute impedance, including transitions. Compare full paths, reference gaps, insertion loss, coupling, shield seams and thermal margins. A different outline or moved connectors would need a separate design decision.

- **Layers and spacing.** [Analog Devices](https://www.analog.com/en/resources/technical-articles/pcbs-layout-guidelines-for-rf--mixedsignal.html) describes the importance of continuous references, geometry and parallel run length. A short feed can still sit beside a clock. Verify that the new layout removes troublesome crossings and reduces coupling. Do not assign performance credit for layer count alone.
- **Shielding and antennas.** Use the existing voice shield as the control. Compare targeted compartments and antenna separation individually. Keep metal clear of the [overhanging S3 antenna](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html). Measure the closed assembly with real cables. A shield cannot recover packets missed during a scan gap. [Silicon Labs’ coexistence guidance](https://docs.silabs.com/coexistence/latest/multiprotocol-wifi-coexistence-fundamentals/03-unmanaged-coexistence) illustrates the isolation tradeoff on other radios. Its numeric limits do not transfer to Skywatch.
- **Power and filtering.** [U3 and U47](../../hardware/parts.json) already supply the voice section and aircraft amplifier separately. U24 shares U43 with both ESP modules through FB5. Compare quiet external supplies with normal operation, then evaluate separate regulation where it measurably helps. Measure filter loss and blocker tolerance together.
- **Mechanics.** The fixed mounting centers span 57.6 mm horizontally and 81.2 mm vertically. The outside SMA centers span 40 mm. A 40 × 50 mm outline cannot preserve the present mounting pattern. Keep the [existing board geometry](../../scripts/layout.py) during the control tests.

## How to decide

Use all three [profiles](README.md) and keep the [acceptance record](acceptance.csv) open until there are calibrated results. For each band, fix the wanted waveform, channel, input reference, gain and decision threshold. Alternate isolated and concurrent measurements on the same unit. Record what remained powered. Repeat with USB active and with the fitted antennas and case. Keep independent reference hardware as a separate comparison of absolute performance.

The **proposed 1 dB internal loss ceiling** is a design goal. It has no measured baseline yet. Calculate the additional required input in dB as the concurrent threshold in dBm minus the isolated threshold in dBm. For voltage at equal impedance, use 20 log₁₀ of the concurrent to isolated ratio. Compare at equal audio SNR or equal decode probability. For the C5, compare only confirmed on-channel intervals and measure missed listening time separately.

- If loss plus the uncertainty of the paired difference is at most 1 dB, the relative check meets the proposal. If loss minus uncertainty exceeds 1 dB, it misses. Otherwise repeat with better resolution.
- A poor receiver can pass the relative check. Also require acceptable absolute sensitivity, strong-signal tolerance and recovery, Remote ID detection by deadline, and reliable data and audio. Establish numeric limits for these before scoring. No averaging across bands or sites.
- Among candidates meeting every agreed limit, prefer the one with the largest repeatable margin on the limiting path. If the difference falls inside measurement uncertainty, report a tie.

## Reproducible phone workload

Run `make check-firmware` and `build/host/tests --test-case='*busy-site*'`. The new host test offers 256 aircraft reports, 64 drone reports and 50 audio frames over one simulated second. For each promptly drained subscriber the real encoder and outbox produced 21,886 application bytes. Whole-message packing took 370 notification payloads at ATT MTU 100 and 106 at MTU 247. These counts exclude status, retransmissions and link overhead. They describe demand at the tested drain cadence.

A third subscriber was deliberately limited to one MTU 100 notification per 20 ms. All 50 audio frames emerged in order while its telemetry queue overflowed. The experiment does not predict the phone’s real service rate.

For live runs use continuous open squelch and a known audio input. Record missing [20 ms sequences](../protocol.md#0x30-audio), longest gap and actual playback. Account for 16-bit wrap and restart counting after reconnect. Log source overruns and failed queue writes as well. The [voice task](../../firmware/main/main/radio.cpp) and [C5 receive callback](../../firmware/drone/main/main.cpp) currently ignore some queue write results, so the client drop counter cannot locate all losses.
