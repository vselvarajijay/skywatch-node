# Rev D studies · Operating requirements and engineering status

**These studies are about Rev D, the current board.** To review it, start with the [review brief](../../hardware/rf-review.md). Most were written on December 26, 2026. Filter FL4 was added on December 28, and the phone link moved to the ESP32-C5 on December 29.

**Next decisions** · [Resolve J3 overload first, then USB startup, switch sequencing and radio architecture](plan.md). Begin independent review now. The prototype remains on hold.

**Design priority** — [Choose the architecture by receiver performance](performance.md). Keep 64 × 88 mm as a comparison. Allow more space or layers if they improve the weakest operating margin. There is no miniaturization target.

**New evidence** · [Amplifier data, leakage and ground returns](rf-model.md) · [21.4 MHz sensitivity](if-threshold.md) · [USB and bias](startup-options.md) · [Switch sequencing](switch-options.md) · [C5 test firmware](c5-bench.md) · [Reception scoring](reception.md)

**For reviewers** — [Start with the circuit decisions, assembly checks and test worksheets](engineering-review.md).

**Confirmed scope** — one receiver design for portable use, fixed installations and busy RF environments near airports and airshows. Assess each separately. Success at a quiet home site cannot offset failure at a busy site.

**Review status** — the use cases are agreed. The test limits below are proposals or open questions. Rev D is the unbuilt reference. No hardware performance has been measured. This project is for observation only and has no safety or navigation role.

**Layout history** — the board includes the ten ground ties behind U40 from the [power pour comparison](rail-study.md), the [perimeter work](edge-stitching.md) and the [J3, J5 and U24 changes](returns.md). The [scan timing experiment](scan-experiment.md) remains a simulation.

## How the receiver should behave

Keep all three SMA connectors together along the top edge. Run 1090 MHz ADS-B and 978 MHz UAT reception, airband AM and Remote ID monitoring together while a phone receives events and audio over Bluetooth LE. Repeat with USB data active. The [current design](../../README.md#three-antenna-inputs) has one voice tuner. It listens on one carrier at a time or scans a list. The C5 shares listening time between Bluetooth and Wi-Fi channels. Measure the resulting gaps.

| Profile | Representative installation | Critical comparison |
|---|---|---|
| Portable | Short antennas, closed case, USB-C power bank, phone nearby | Compare clear placement with normal hand and body proximity. Change orientation, phone activity, power bank and cable separately. Log weak-signal reception and supply interruptions. |
| Fixed | External antennas, measured feeder losses, mains USB supply or computer | Compare short reference feeds with the installed cables. Repeat with USB traffic, light and heavy load, and sustained reception. Log noise, temperature, resets and stale tracks. |
| Airport or airshow | Both portable and fixed arrangements, dense traffic, strong and weak signals together | Hold a weak wanted signal constant. Introduce a strong neighbor, then remove it. Measure the onset of lost reception and time to recover. Repeat while streaming audio and tracking many contacts. |

## Acceptance checks

Run a quiet baseline for each receiver, then enable each other subsystem individually and finally all normal functions. Use the same unit, input reference, settings and traffic in each pair. Validate the installed system separately with its actual antennas and enclosure. Record [results by profile](acceptance.csv). A bench comparison alone cannot establish field range.

| Function | Evidence required | Decision |
|---|---|---|
| Voice at J2 | Measure the carrier needed for 10 dB recovered audio SNR with a 1 kHz tone, 30% AM and 3 kHz noise bandwidth. Use RMS voltage across 50 Ω at J2. Check 118, 127.5 and 137 MHz, retuning, both gain states and the worst channels found during the sweep. | Propose ≤1 µV in high gain with all normal functions active, without an external blocker. Record distortion, low-gain overload and recovery separately. |
| Aircraft at J3 | For each band measure weak and strong endpoints at 90% and 95% valid packet decoding, first alone and then together. Record packet type, input power, count, confidence interval and module firmware. | Propose ≥90% valid at −89 dBm Mode S and −94 dBm UAT at J3 in concurrent operation. Establish safe input limits separately. Keep raw packet counts separate from application tracks. |
| Remote ID at J4 | Compare fixed-channel reception with hopping and BLE scanning. Test 2.4 and 5 GHz, including channels 44 and 149. Record actual listening time, fraction detected by deadline, missed trials, median and 95th-percentile time to first report. | Screen for ≥95% detected within 5 s per type and channel with randomized start times and strong one-second broadcasts. Count trials with no detection. |
| Internal interference | Measure the change in required signal power at the same SNR or decode threshold. Compare C5 sensitivity while actually on channel. | Propose ≤1 dB desensitization per receiver and ≤1 dB integrated noise rise at fixed gain and bandwidth, including uncertainty. Also meet the absolute target. Keep inconclusive measurements open. |
| Strong interference | Check strong aircraft on the other band, pulsed 1030 MHz interference, adjacent voice channels, FM broadcast, weather-radio images and nearby phone activity. | Set blocker levels and recovery limits from site observations and component limits. The internal 1 dB proposal does not apply to arbitrary external signals. |
| Power and delivery | Log rail extrema, temperatures, restarts, audio sequence gaps, queue drops, contact age and client latency. Repeat startup, USB reconnect and sustained load. | Require operation within component limits, no unintended resets and no silent loss of fresh data under the agreed load. Establish load, duration, ambient limits and delivery thresholds before scoring. |

Use calibrated, shielded, conducted fixtures for controlled RF stimuli after checking input limits. Field observations are receive-only. Record antenna details, feeder loss, supply, orientation, software versions, calibration, uncertainty and a reference receiver or known input. A status message alone cannot verify reception.

### Two constraints that affect the design

**Voice margin.** The [Rev D budget](../../scripts/radio_budget.py) predicts 0.59 µV typical, 0.95 µV with poor parts and 1.10 µV if U7 also loses 6 dB at 21.4 MHz. To spend a full 1 dB on internal interference and still meet 1 µV, the quiet threshold would need to be at most 1 / 10^(1/20) ≈ **0.89 µV** before measurement uncertainty. Verify the powered U7 input and recovered audio before adding gain. The same receiver must handle nearby strong signals.

**Dense sites.** The [contact tables](../../firmware/core/contacts.h) hold 256 aircraft entries and 64 drone entries. One aircraft heard on both bands uses two entries. Exercise 255, 256 and 257 aircraft entries and 63, 64 and 65 drone entries. Distinguish expiry, eviction, missed listening time, decoder loss and delivery loss. Check one phone first, then stress the [documented client limit](../protocol.md#bluetooth) of three phones with USB active. The [protocol](../protocol.md) permits shared tuning without pairing. Review who should control tuning at public events.

## Circuit review

| Review | What drives the next decision |
|---|---|
| [Aircraft](aircraft.md) | Establish weak and strong endpoints with a passive reference. Protect both receive bands. |
| [USB-C and power](power.md) | Resolve [USB-C startup and source detection](usb-attach.md), rail tolerance, L33 sourcing, C121 lifecycle and regulator stability. |
| [Airband](voice.md) | Check [switch supply and control](switch.md), U7 loading, mixer terminations and oscillator leakage. |
| [Remote ID](remote-id.md) | Measure actual listening time and detection delay separately from RF sensitivity. |

The reports cover the highest-risk blocks. Full package, pin and assembly sign-off, active RF models and physical tests remain open. Keep the [original layout review](../rf-audit/feedback/README.md) as the control.

### Software evidence

The [host stress cases](../../firmware/host/test_busy_site.cpp) exercised 256 aircraft entries, 64 drone entries and continuous audio with one USB client, two promptly drained phone queues and a stalled phone queue. The three fast clients each received all 740 generated messages over two simulated seconds. The stalled client reported its own queue loss. This does not exercise radio throughput, Wi-Fi dwell, upstream RTOS queues or errors during BLE notification. The [hardware hello](../../firmware/main/main/main.cpp) now reports D, matching the source design. Record the commit for each trial as well.

### Review basis

Start with the [Rev D RF questions](../../hardware/rf-review.md#please-check), [pin assignments](../rf-audit/after/pin-nets.csv) and [layout findings](../rf-audit/feedback/README.md). Check the actual components, supply limits, firmware modes and RF paths against manufacturer data. Prioritize the shared aircraft amplifier ahead of the narrow filters, USB startup and power sequencing, C5 scanning while it serves phones, and then the voice input and mixer. Record any missing instrument or hardware evidence explicitly.

Use reception and delivery results to choose the stack, gain, filtering, shielding and space between subsystems. Submit proposed circuit or mechanical changes separately for review.
