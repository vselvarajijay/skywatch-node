# Radio board test plan

Written on 2026-12-24, before any board exists. **Nothing here has been run.** The limits are fixed now so that results cannot move them. If one has to change, change it here and in `software/noise_test.py` together, and say why in the commit.

Order: 1, 2 and 3 on the bench, then 4 and 5 beside the dev kit, then 6.

## 1. First power-on

| Test | Pass |
|---|---|
| Resistance from 5 V, 3.3 V, 3V3_R and 3V3_A to ground, unpowered | Above 100 Ω each |
| Current from USB with no firmware | Below 150 mA |
| 3.3 V at C41 and TP5 | 3.2-3.4 V |
| USB on stock JetPack: `lsusb`, `arecord -l`, `ls /dev/serial/by-id` | One sound card, two serial ports, nothing installed |
| Resistance from every J6 pin to ground, unplugged | Above 10 MΩ |

## 2. Push-to-talk, with an LED or a meter only

**No radio is connected at any point.** Put a 3 V battery, a 1 kΩ resistor and an LED in series with J6 pins 5 and 6. The LED shows the contact. Record it with a scope where a time is given.

| Test | Pass |
|---|---|
| Plug in USB 20 times | The LED never lights, not even briefly |
| Short RUN (TP9) to ground 20 times, half of them while talking | Off within 50 ms, stays off |
| Halt the processor over SWD while talking | Off within 200 ms |
| Unplug USB while talking; kill the tool while talking | Off within 50 ms; off within 0.5 s |
| Talk without letting go | Firmware ends it at 20 ± 0.5 s |
| **Hardware cutoff.** Hold RUN at ground. Feed a 1 kHz, 3.3 V square wave through 1 kΩ into C78's processor side | Off after 20-30 s, and stays off until the signal stops for 1 s. Repeat 10 times. |
| Hold that input at 3.3 V, then at 0 V | The LED never lights |
| Pipe text into `radio_board.py talk` instead of typing | Refused |
| Contact resistance with USB unplugged, at the start of every session | Above 1 MΩ |

Any failure stops all work with the jack.

## 3. Sensitivity and overload

Signal generator into J2, 30 % AM at 1 kHz, at 118.0, 122.0, 127.5, 133.0 and 137.0 MHz.

| Test | Pass |
|---|---|
| Level for 10 dB signal-to-noise, high gain | 1.5 µV or better. The calculation says 0.6 typical, 1.04 worst. |
| Level that distorts, on channel, high gain | -40 dBm or higher |
| The same, generator 100 kHz off channel | -15 dBm or higher |
| Gain returns to high after a strong signal | Within 1 s |
| Oscillator at J2 | -57 dBm or lower |
| Recorded audio against a pulse fed to J2 and timed by the computer | Within 50 ms over one hour |

## 4. Noise beside the dev kit

### Set-up

- Board flat on a non-metal table, 30 cm from the dev kit. Same place and cables for every run.
- Each run twice: once with a 50 Ω load on J2, which shows noise that gets into the board, and once with the antenna 3 m from the dev kit, which shows noise the antenna picks up.
- **Baseline:** a laptop on battery runs the board. The dev kit is unplugged from the wall. Other equipment nearby is off.
- The laptop also runs the board for conditions 1-10, so only the dev kit changes. Condition 11 moves the USB cable to the dev kit.
- Repeat the baseline at the end. **If its median has moved by more than 1 dB, discard the session.**
- First check that the board can see a change at all: a generator at the baseline noise level must raise the reading by at least 2 dB. The Si4732 reports whole decibels and may have a floor of its own. If it fails, use the RTL-SDR's numbers instead.

`python3 software/noise_test.py measure --condition NAME --output FILE` steps through 761 channels, 118 to 137 MHz every 25 kHz. `compare BASELINE FILE` applies the limits.

### Conditions

| # | Dev kit | Ethernet | Extra |
|---|---|---|---|
| Baseline | Off, unplugged | Unplugged | |
| 1 | On, idle | Unplugged | |
| 2 | Full GPU load | Unplugged | |
| 3 | Idle | 100 Mb/s | `sudo ethtool -s eth0 speed 100 duplex full autoneg on`, `iperf3` running |
| 4 | Idle | Gigabit | `iperf3` running |
| 5 | Full GPU load | Gigabit | `iperf3` running |
| 6 | Idle | Unplugged | USB 3 drive copying |
| 7 | Idle | Unplugged | NVMe reading and writing, `fio` |
| 8 | Idle | Unplugged | Monitor on, through a DisplayPort-to-HDMI adapter, 1080p60 |
| 9 | Idle | Unplugged | The same monitor and adapter unplugged from the dev kit |
| 10 | Full GPU load | Gigabit | USB 3, NVMe and monitor all busy |
| 11 | As 10 | Gigabit | The dev kit runs the radio board itself |
| P1-P11 | Repeat 1-11 | As above | Dev kit powered by an 802.3bt PoE splitter instead of its adapter |

Conditions P1 and P2 with Ethernet "unplugged" keep the splitter's PoE cable and leave its data cable off the dev kit.

Also record for each: the ADS-B message count over ten minutes, and the splitter's or adapter's input power.

**Splitter:** Planet POE-172S, set to **19 V, never 24 V** (the dev kit's limit is 20 V). About £61. Its datasheet does not state polarity or isolation: check both with a meter first. It needs an 802.3bt switch or injector.

**RTL-SDR comparison:** for the baseline and conditions 1, 4, 5, 8, 10 and P10, move the same antenna cable to an RTL-SDR and run `noise_test.py measure --rtl-sdr`. Absolute levels of the two receivers cannot be compared. Compare how much each one rises over its own baseline.

### Limits

Rise over the baseline, antenna connected:

| Measure | Limit |
|---|---|
| Median of all channels | 3 dB |
| Channels that rise more than 6 dB | 2 % of them |
| Largest rise from 124.9 to 125.1 MHz | 6 dB |
| ADS-B messages, against an ADS-B receiver 10 m away counted over the same time | At most 20 % fewer than in the baseline |
| Our board's median rise against the RTL-SDR's | No more than 3 dB worse |

3 dB of noise costs about 30 % of voice range in free space, and 6 dB about half.

## 5. DisplayPort to HDMI

This decides whether a converter chip can go on the carrier. Use at least three active adapters, and note the chip inside each. Test on JetPack 6.2.3 and on the newest 7.x.

| Test | Pass, on both releases, with no change to the device tree |
|---|---|
| Cold boot with the monitor connected, 10 times | Picture every time |
| Boot without a monitor, connect it later | Picture |
| Unplug and replug 10 times | Picture every time, correct resolution |
| 1080p60 and 4K60 | Offered and stable for one hour |
| Boot menu and HDMI sound | Record only |

Also run `find /proc/device-tree/ -name 'hdcp_enabled*'`. On AGX Orin that property broke some adapters.

## 6. Power

Measure at the dev kit's input with a meter that logs peaks: cold boot, idle, and one hour of full load in the 7 W and 15 W modes. Monitor, keyboard, mouse, NVMe and Wi-Fi connected.

| Result | Meaning |
|---|---|
| One-hour average below 21.8 W and no peak above 25 W | 15 W mode on PoE+ may be reconsidered |
| Anything higher | 15 W mode needs 802.3bt |

## What would change the carrier

| Result | Change |
|---|---|
| Everything passes | Reuse the airband block unchanged |
| Fails with the 50 Ω load too | The noise enters through the board: more shielding, supply filtering, or the oscillator inside the can |
| Fails only with the antenna | The noise is radiated: the antenna must be mounted away from the board on coax, and the carrier needs a metal case or can over the Jetson end |
| Fails near 125 MHz only at gigabit | Shielded Ethernet jack at the far end, and document 125 MHz as degraded. If it still fails, offer a 100 Mb/s setting. |
| Fails with the monitor on, passes at 9 | Keep the DisplayPort connector and drop the HDMI converter |
| Fails with USB 3 or NVMe busy | Move those connectors to the far end and shield them. If ADS-B fails, add a filter ahead of the module. |
| Fails only on PoE | Change the PoE supply's switching frequency or filtering, or keep PoE in an external splitter |
| Fails when the GPU is loaded | Shield the module's power supplies. Consider keeping the radios on a separate USB board for good. |
| The RTL-SDR rises 3 dB less than ours | The fault is in our receiver, not the dev kit. Go back to the RF reviewer. |
| Condition 10 fails after two rounds of fixes | **Do not put the radios on the carrier.** Sell the radio board as a separate unit. |
| Any adapter fails test 5 | DisplayPort stays |
| Push-to-talk fails test 2 | No jack on the carrier until it is redesigned and reviewed |
