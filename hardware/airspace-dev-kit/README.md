# Airspace dev kit: feasibility report

Date: 2026-12-24. Status: research only. There is no schematic, no layout and no hardware. Nothing here has been tested or reviewed by an engineer.

The board would be a carrier for a Jetson Orin Nano module with a tower radio receiver, an ADS-B receiver and Power over Ethernet. It receives only. It is not certified and must not be used for navigation, separation or anything safety-critical.

How facts are marked:

- **[V]** verified: read in the linked source.
- **[A]** assumed: an estimate, a calculation on assumed inputs, or something seen only in a search result or second-hand.

> **The carrier is now a two-board stack,** not one 160 x 110 mm board. See [the carrier unit](../carrier/README.md). Sizes and board counts below are from before that.

## Stage 2 decisions

Decided on 2026-12-24. Where this section and the report below differ, this section is right. Stage 2 is the [USB radio board](../radio-board/README.md) and its [test plan](../../docs/radio-board-test-plan.md), not the carrier.

### 1. One flash per module, one command

`scripts/flash_module.sh /path/to/Linux_for_Tegra` makes NVIDIA's one-line change for a carrier without their EEPROM and runs their flash command. It asks before it erases. It was tried only against stand-in files, never on a module.

### 2. USB

Three USB-A ports, and one USB-C wired like the dev kit's for flashing and SSH. This matches the block diagram below.

### 3. HDMI: not confirmed

**We could not confirm that an onboard DisplayPort-to-HDMI converter works on every stock JetPack, and we found no suitable chip in stock. Do not design it in yet.**

What NVIDIA's forum shows for active adapters, which use the same kind of chip:

| Case | Result |
|---|---|
| Orin Nano dev kit, [one adapter](https://forums.developer.nvidia.com/t/326303) | Works |
| Orin Nano dev kit, JetPack 7.2.1, [an adapter that worked on 6.2.3](https://forums.developer.nvidia.com/t/383229) | Lost the monitor's details and fell back to 640x480. Closed without a fix. |
| AGX Orin, r36.4.4, [an adapter that worked on r36.3](https://forums.developer.nvidia.com/t/365979) | Fails |
| AGX Orin, r36.5, [a passive adapter](https://forums.developer.nvidia.com/t/368980) | Fixed only by a device tree change, which we ruled out |

| Chip | For | Against | Price and stock |
|---|---|---|---|
| **Parade PS176, provisional choice** | DisplayPort 1.2a to 4K60, firmware inside, 0.58 W at 4K60 | Crystal frequency not found; datasheet marked confidential | [LCSC](https://www.lcsc.com/product-detail/C209703.html): $5.09 for one, $3.42 for 100, **stock 0** |
| Lontium LT8711UXC, fallback | 4K60, firmware inside, about 0.77 W at 4K60 (calculated) | 27 MHz crystal: harmonic on 135 MHz | No listing found |
| Kinetic MCDP2900 | 4K60 | Needs external signed firmware | Marked obsolete at DigiKey |

- **Radio conflict.** HDMI's clock is 148.5 MHz at 1080p60 and at 4K60. That is inside our oscillator's range, 139-159 MHz. Some 1680x1050 modes use 119 MHz, inside the airband.
- **License.** The maker of an HDMI product must be a licensed adopter: [$10,000 a year, or $5,000 a year plus $1 a unit, plus royalties](https://hdmi.org/register/adopterregister). We found no exemption for open hardware. Ask before selling.
- **Next.** Run test 5 of the test plan with three adapters. Ask Parade and Lontium for samples, a quote and whether parts arrive programmed. **If any of that fails, keep the DisplayPort connector** and include an adapter that passed.

### 4. PoE+ and the 15 W mode

**PoE+ cannot guarantee the 15 W mode. Use 802.3bt for it, and the 7 W mode on PoE+.**

All loads are estimates except the keyboard, mouse and converter, which come from published measurements or datasheets.

| Load (W) | Typical | Peak |
|---|---:|---:|
| Module, 15 W mode | 15.0 | 15.0 |
| NVMe SSD | 3.0 | 4.6 |
| Wi-Fi card | 1.0 | 2.2 |
| HDMI converter | 0.8 | 0.8 |
| HDMI connector's 5 V pin | 0.3 | 0.3 |
| Keyboard and mouse, [about 0.1 measured](https://web.eece.maine.edu/~vweaver/projects/power_measurement/reu_2016_final_paper.pdf) | 0.5 | 0.5 |
| Hub, lights | 1.0 | 1.0 |
| Fan | 0.4 | 0.75 |
| Radios and microcontroller | 0.9 | 1.1 |
| **At the loads** | **22.9** | **26.3** |
| On the 12 V rail, 92 % conversion | 24.9 | 28.5 |
| **At the RJ45, 93 % conversion** | **26.8** | **30.7** |
| PoE+ delivers | 25.5 | 25.5 |
| **Short by** | **1.3** | **5.2** |

The other way round: PoE+ leaves 21.8 W for the loads. That is 13.9 W for the module in the typical case and 10.6 W at the peak. No other USB device could be powered.

A module in 15 W mode often draws less than 15 W, so many workloads would fit. A moment above the limit makes the switch cut the power, though, and the Jetson loses power without warning. We found no published measurement of the whole dev kit at boot or at 15 W. Test 6 of the test plan measures it.

The mode set with `nvpmodel` [survives a power cycle](https://docs.nvidia.com/jetson/archives/r36.4.4/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html). On the "super" setup the default is 25 W, so it must be changed before the first PoE+ boot.

### 5. ADS-B receiver

ADSBee m1421 for the prototype, on a serial link with a header for another receiver. License, price and stock are in the [radio board's README](../radio-board/README.md#ads-b-receiver). The vendor states no lead time.

### Other changes since Stage 1

- The microcontroller is an RP2040, not an RP2354A. Its core regulator is linear, so there is no switching supply beside the receivers.
- Pins 7 and 8 of the handheld jack are not connected. Cable detection would have needed a second isolated supply. The contact is open without a cable anyway.
- Handheld audio goes through the microcontroller's own converters. No audio chip.

## Summary

The board looks buildable. Five findings affect the goal:

1. **"No reflashing" is not guaranteed.** Stock boot firmware reads an ID EEPROM on the carrier. NVIDIA advises custom boards not to copy it. We found no permission to do so. The fallback is one USB flash per module with one changed line.
2. **Production modules always need one flash.** They ship without software. Only a module already set up in a dev kit can boot straight away.
3. **NVMe boot is documented for both module types,** but nobody can confirm it on this carrier until the carrier exists.
4. **Dev kit modules must not go into a product you sell.** Sell the carrier alone, or use production modules.
5. **A PoE+ switch is not enough for full speed.** It supports the 7 W module mode, not reliably the 15 W mode. The 25 W mode needs 802.3bt.

## 1. NVIDIA files

| File | Needed for | Got it? |
|---|---|---|
| P3768 A04 reference design (32 MB zip) | Schematics, layout, BOM, stack-up | Yes, no login [V] |
| Carrier Board Specification SP-11324-001 v1.3 | Connector pins, supply limits | Yes [V] |
| Orin NX/Nano Design Guide DG-10931-001 v1.5 | Module pins, sequencing, routing rules | Yes [V] |
| Thermal Design Guide TDG-11127-001 v1.5 | Heat per component | Yes [V] |
| Orin NX data sheet DS-10712-001 v1.7 | Module electrical limits | Yes [V] |
| **Orin Nano data sheet DS v1.7** | Orin Nano input limits | **No. Needs a login.** |
| Orin Nano pinmux spreadsheet, module STEP model | Pin check, case design | Opens without a login; not used yet |

**What you need to get:** sign in to the [Jetson Download Center](https://developer.nvidia.com/embedded/downloads) and download "Jetson Orin Nano Series Modules Data Sheet". Keep it, and every other NVIDIA file, out of this repository.

## 2. File formats and license

| NVIDIA format | KiCad support |
|---|---|
| Schematic, Concept | No importer found |
| Schematic, OrCAD `.DSN` | Only in the KiCad 11 release candidate [A] |
| Layout, Allegro `.brd` | Imported by KiCad 10, with some pad shapes and constraints lost [A] |

This repository uses KiCad 9, which reads none of them.

**License.** The zip has no license file. The stack-up drawing says it "contains information which is the proprietary property of NVIDIA", is received in confidence and may not be disclosed without written consent [V]. An NVIDIA moderator said in 2020, about a different carrier, that such files are shared for designing carriers, including commercial ones [A].

**Recommendation: redraw.** Draw our own schematic in KiCad from the published pin tables and the chip datasheets. Do not import, trace or commit NVIDIA's files. Ask NVIDIA in writing whether an openly licensed board with the same wiring is acceptable.

[Antmicro's jetson-orin-baseboard](https://github.com/antmicro/jetson-orin-baseboard) is a useful starting point: Apache-2.0, KiCad, 120 × 60 mm, 8 layers, isolated 802.3bt and NVMe. It does not match the P3768: it has no USB hub and no ID EEPROM [V]. Reused parts must keep the Apache-2.0 notices.

## 3. Block diagram, power and heat

```mermaid
flowchart LR
    subgraph PWR[Power end]
        RJ[RJ45, data and PoE] --> PD[Isolated PoE module, 12 V]
        PD --> SEL[Source selector, jack first]
        DC[DC jack] --> SEL
        SEL --> REG[5 V, 3.3 V, 1.8 V]
    end
    subgraph DIG[Middle]
        SOM[Orin Nano module]
        HUB[USB hub]
        SSD[NVMe SSD, M.2 Key M]
        WIFI[Wi-Fi and Bluetooth, M.2 Key E]
        USBC[USB-C, flashing and SSH]
        DP[DisplayPort, or HDMI if the converter passes]
        UA[3 USB-A ports]
        EE[ID EEPROM]
    end
    subgraph RF[Radio end, shielded]
        MCU[RP2040 microcontroller]
        AIR[Airband receiver] --- S1[SMA 118-137 MHz]
        ADSB[ADS-B module] --- S2[SMA 1090 MHz]
    end
    ISO[Isolated audio and push-to-talk] --- JK[Handheld radio jack]
    REG --> SOM
    REG --> MCU
    RJ -- gigabit data --> SOM
    SOM -- PCIe x4 --> SSD
    SOM -- PCIe x1 --> WIFI
    SOM --- USBC
    SOM --> DP
    SOM --- EE
    SOM --- HUB
    HUB --- UA
    HUB -- internal USB --- MCU
    MCU --- AIR
    MCU --- ADSB
    MCU --- ISO
```

The module has three USB 2.0 ports: USB-C, the hub and the Key E slot use them all [V]. The microcontroller therefore takes one of the hub's four ports, and **the board has three USB-A ports, not four**.

### Power budget

All loads except the module are assumed [A]. They must be measured on a dev kit.

| Load (W) | 15 W mode | 25 W mode | Maximum |
|---|---:|---:|---:|
| Module | 15 | 25 | 25 |
| NVMe SSD | 3 | 5 | 6.9 |
| Wi-Fi card | 1 | 1.5 | 2.6 |
| USB-A devices | 2.5 | 2.5 | 10 |
| USB-C output | 0 | 0 | 2.5 |
| Hub, DisplayPort, lights | 1 | 1.2 | 2.7 |
| Fan | 0.4 | 0.75 | 0.75 |
| Airband and microcontroller | 0.8 | 0.8 | 1 |
| ADS-B | 0.5 | 0.5 | 1 |
| **Total at the loads** | **24.2** | **37.3** | **52.5** |
| On the 12 V rail, 92 % conversion | 26.3 | 40.5 | 57.0 |
| At the RJ45, 93 % conversion | 28.3 | 43.5 | **61.3** |

- 802.3bt class 6 delivers 51 W at the board. The PoE module proposed below is limited to 48 W continuous. **25 W mode fits. The all-maximum case does not fit on PoE**, so the USB ports need a shared limit of about 5 W on PoE, or the DC jack.
- "Maximum" uses 25 W for the module. MAXN SUPER has no fixed cap and could draw more. The carrier's module supply is 5 V at 5 A [V], which is 25 W.
- The 40 W mode of the Orin NX needs at least 8 V on the module [V]. This 5 V carrier cannot support it, and neither can the P3768.

### What happens on each power source

The PoE module's grant outputs must be read before any large load starts.

| Source | Power at the board | Behavior |
|---|---|---|
| 802.3bt class 6 | 51 W | All module modes. USB-A shares about 5 W. |
| PoE+ (802.3at) | 25.5 W, about 23 W on 12 V | USB-A off, amber light, 7 W mode. |
| 802.3af | 12.95 W | Jetson stays off, red light. |
| DC jack | Set by the supply, 9-20 V | Everything on. |

**Weak point:** stock JetPack does not know what the switch granted. A small service, added without touching the kernel, would select the 7 W mode. Until it runs, the saved mode applies and boot could draw too much. A hardware current limit must catch that. After three trips the board stays off instead of rebooting forever. Peak boot power must be measured first.

### Power parts

- **PoE:** Silvertel Ag59612-LPB, 12 V, $19.99, 157 in stock at DigiKey. The vendor claims isolation for 1500 V impulses only and does not publish the switching frequency. Third-event grant behavior is undocumented. TI's controller alternatives had no stock.
- **PoE jack:** Bel 0826-1X1T-HS-F, rated for four-pair power, $11.15, 1,693 in stock.
- **Switchover:** LTC4418, $8.85, 1,627 in stock at DigiKey. The jack has priority; if it is missing or below about 9 V the board uses PoE. Selection happens after the isolation barrier.
- **Known gap:** while the jack carries the load, the switch may cut an idle PoE port. Unplugging the jack would then reboot the Jetson. A small constant PoE load should prevent this; test it.

### Heat

NVIDIA's thermal guide gives 20.2 W in the Orin chip in 25 W mode, 11.8 W in 15 W mode, and a 99 °C limit [V]. The rest is calculated [A], for 50 °C air at the heatsink and a 90 °C chip target:

| | 15 W mode | 25 W mode |
|---|---:|---:|
| Heat inside the case | 26 W | 41 W |
| Heatsink needed, or better | 3.2 °C/W | 1.7 °C/W |
| Case air rise at 10 CFM | 4.5 °C | 7.2 °C |

Plan: keep the dev kit's heatsink and fan on the module, add a case fan at the power end, and exhaust away from the radio end. A printed case needs vents. PLA softens at these temperatures; use PETG or ASA [A]. A sealed outdoor case is a new thermal design.

## 4. Modules, EEPROM and booting

### Modules

| Module | Part | microSD on module | Supported here |
|---|---|---|---|
| Orin Nano 8GB, dev kit | P3767-0005 | Yes | Yes, for development |
| Orin Nano 8GB, production | P3767-0003 | No | Yes |
| Orin Nano 4GB, production | P3767-0004 | No | Yes |
| Orin NX 8GB / 16GB | P3767-0001 / -0000 | No | Possible up to 25 W; not a target |

**Selling with the dev kit module: no.** NVIDIA's [FAQ](https://developer.nvidia.com/embedded/faq) says the kits "are not for production use" [V]. Its [warranty page](https://www.nvidia.com/en-us/support/warranty/jetson-developer-kits-modules-tegra/) says they are "not intended for resale or integration into end products" and that doing so voids the warranty [V]. A buyer can fit their own dev kit module for development.

### ID EEPROM

| Question | Answer |
|---|---|
| Where | I2C2, 7-bit address 0x57, 256 bytes; AT24C02D on the P3768 [V] |
| Contents | Version, board part number (containing `3768`), serial number, MAC address fields, CRC-8 in byte 255 [V] |
| Does stock firmware need it? | Yes. Without one, NVIDIA says to change `cvb_eeprom_read_size` from `0x100` to `0x0` and flash [V] |
| May we copy it? | **No permission found.** NVIDIA says a custom board should coordinate its part number with them [V]. The Design Guide also says to avoid address 0x57 [V] |
| Would our own content work? | Unknown. It may be enough that the chip answers |

**Recommendation:** fit the chip at 0x57, do not write NVIDIA's part number, and ask NVIDIA in writing. In parallel, test on a dev kit whether blank or project-specific content boots. If neither works or NVIDIA objects, each module needs one flash with the changed line. This is a boot configuration change, not a kernel or device tree change.

### Booting from NVMe

- Both module types start from flash memory on the module and can load the system from NVMe. One NVIDIA configuration covers them, and the module's identity selects the rest [V].
- Use the x4 Key M slot, wired as J11 on the P3768.
- **Dev kit module:** should boot its existing NVMe SSD if the EEPROM check passes and its firmware matches the JetPack version. Firmware older than 36.0 must be updated first.
- **Production module:** needs one USB-C flash: `sudo ./l4t_initrd_flash.sh --erase-all jetson-orin-nano-devkit-super internal`.
- **microSD:** the board never needs it. Leave it empty: NVIDIA's guide says removable drives come before NVMe, but its example boot order does not settle where SD falls [V].

**Your request to confirm this:** confirmed in NVIDIA's documents for both module types, not on this carrier. That takes a cold-boot test of each module on the finished board.

## 5. Radios

### How the radios connect

**Recommendation: the microcontroller over internal USB.**

| | Microcontroller over USB | Direct I2S and I2C |
|---|---|---|
| Stock JetPack | USB audio is built in and USB serial is a module in the 36.x and 39.2.2 kernel settings [V] | Pin settings and a device tree change needed [V] |
| Si4732 clocks | Supplied by the microcontroller | Jetson must start and stop them in the right order |
| Failure | Radio section can be reset alone | Tied to the Jetson audio setup |
| Cost | About $2 and new firmware | No extra chip |

The kernel settings were read from source, not from a running Jetson. The microcontroller would be an RP2354A ($1.29, 3,973 in stock). TinyUSB (MIT) has a combined audio and serial example. We found no existing firmware that joins that with the Si4732, so we must write it.

It appears as one sound card (tower and handheld audio) and two serial ports (control, ADS-B).

### Airband

Reuse Rev C with the crystal filter ahead of the IF amplifier, from the local `rev-c-filter-first` branch. Calculated, not measured: typical sensitivity 0.58 µV, and a 5 W handheld 100 kHz or more off channel overloads it within about 41 m instead of 644 m. The RF review Rev C is waiting for has not happened, so its findings cannot be included yet.

New items for this board:

- **Input limiter.** By a free-space estimate, a 5 W handheld at 1 m puts about +22 dBm into the antenna [A]. The amplifier's damage limit is +23 dBm for five minutes [V].
- **Oscillator leakage.** The US limit at the antenna connector is 2 nW (-57 dBm) [V]. The mixer's oscillator leaks back toward the antenna, and we have no figure for how much the amplifier blocks.

### ADS-B receiver

| | ADSBee m1421 | ADSBee m1090 | Aerobits TT-SC1 | uAvionix pingModule | Discrete |
|---|---|---|---|---|---|
| Price | $48, or $75 US-made | $95 | €124 (EXT €240) | Not published | Log detector alone $23 |
| Stock | 130 / 7 | 111 | In stock, no count | Volume orders only | Poor |
| Sensitivity, vendor claim | -89 dBm | -70, or -84 with amplifier | -85 dBm | -84 dBm | Ours to prove |
| Interface | UART | USB, UART, SPI | UART | UART | - |
| Works with readsb | Beast output | Beast output | Converter needed | Converter needed | Depends |
| License | GPL-3.0 design; sold as a unit | GPL-3.0 design; sold as a unit | Closed | Closed | Ours |

**Recommendation: [ADSBee m1421](https://pantsforbirds.com/product/adsbee-m1421/).** It was not on your list. It is the cheapest and claims the best sensitivity. The risk is that it launched in August 2026. Buy the module; do not copy its GPL-3.0 design. Get written confirmation that it may be used in a product. Its chips can transmit on other bands, so leave its 2.4 GHz pin unconnected and lock the firmware to receive. Fallback: m1090 with an amplifier.

### Handheld radio jack

**Jack: 8-pin M8, A-coded, threaded.** It locks, has enough contacts for three isolated pairs, and cannot be confused with Ethernet, power or headphones.

| Pins | Signal |
|---|---|
| 1, 2 | Audio from the radio, through a 600 Ω 1:1 transformer |
| 3, 4 | Audio to the radio's microphone input, through a second transformer, adjustable level |
| 5, 6 | Push-to-talk: an isolated solid-state contact, open when unpowered |
| 7, 8 | Spare: cable detection |

**Cable:** one board cable ending in standard aviation headset plugs (PJ-055B for audio, PJ-068 for microphone) plus a 3.5 mm push-to-talk plug. It plugs into the radio maker's own headset adapter, so we do not depend on unpublished radio pinouts.

| Radio | Adapter |
|---|---|
| Icom A25 | OPC-2379, $77.50 [V] |
| Icom A16 | OPC-2401, about $105-138 [A] |
| Icom A24 / A6 | OPC-499, about $76 [A] |
| Yaesu FTA-250L, 450L, 550L, 750L, 850L | SCU-42, about $35; confirm each model [A] |
| Sporty's PJ2+ | None: it has aviation jacks [V] |
| Rexon RHP-530 | Reported as included [A] |

Each adapter needs a test, because it is unknown which ones pass push-to-talk through the microphone plug.

**Push-to-talk safety:**

- Off at power-up, on reset and when the cable is unplugged.
- A separate hardware timer releases it after about 30 s, whatever the Jetson or microcontroller does. Handheld timers can be switched off.
- The software must send a repeated "still talking" signal, or it releases.
- The onboard receivers are muted while it is keyed.

**Transmit rules (US, not legal advice):** the board emits no radio signal, but the Jetson would be keying a transmitter. A ground station needs its own FCC license; the aircraft exemption does not cover it ([87.18](https://www.law.cornell.edu/cfr/text/47/87.18)) [V]. Automated airport advisories may transmit only when an aircraft asks, after checking the channel is clear, and for under a minute ([87.219](https://www.law.cornell.edu/cfr/text/47/87.219)) [V]. **Default to a person starting every transmission.** An AI that makes unprompted calls does not appear to fit these rules; get legal advice first.

## 6. Noise

| Source | Frequency | Conflict |
|---|---|---|
| Gigabit Ethernet | 125 MHz | **Directly on 125.0 MHz** |
| Ethernet reference | 25 MHz | 125 MHz; 150 MHz (oscillator range) |
| USB hub, microcontroller crystals | 12 MHz | **120 and 132 MHz**; 1092 MHz |
| Microcontroller core | 150 MHz default | Oscillator range; choose another speed |
| Microcontroller USB | 48 MHz | 144 MHz (oscillator range) |
| Si5351A crystal | 27 MHz | 135 MHz; 162 MHz |
| Digital audio | 3.072 MHz | Six frequencies across the airband; 1090.56 MHz |
| Si4732 clock | 32.768 kHz | 21.398 MHz, inside the IF filter |
| PCIe reference | 100 MHz | None |
| USB 2.0 | 480 MHz | None |
| ADS-B module crystals | 32 and 48 MHz | 128 MHz; 144 MHz |
| Switching regulators, PoE | 0.1-2.2 MHz, not all known | Harmonics everywhere, weaker with order |
| USB 3, PCIe data | Wideband | May raise the 1090 MHz noise floor |

Harmonics were calculated; their strength was not. Wi-Fi card, SSD and module-internal clocks are not published in what we read. Expect some channels, 125.0 MHz above all, to be less sensitive.

Layout rules: radio end opposite the PoE end; a separate shield can for each receiver; low-noise linear regulators for the radios; audio lines slowed with series resistors; clocks off when unused; Ethernet and USB 3 routed away from the radio end; antennas mounted off the board on coax.

## 7. Size, parts and cost

- **Size:** about 160 × 110 mm [A]. The dev kit is 100 × 79 mm.
- **Layers:** 8 recommended [A]. The P3768 uses 6 at 1.57 mm, with 85, 90 and 95 Ω pairs [V]. Two more layers give the radios unbroken ground and cost roughly $75 more per batch of five.

| Main part | Price | Stock |
|---|---:|---:|
| Module socket, TE 2309413-1 | $1.95 | 3,548 |
| USB hub, RTS5420-GR | $6.93 | 2,077 |
| USB-C mux, PI3DBS12212A | $1.25 | **26** |
| USB-C controller, FUSB301 | $0.86 | 13,639 |
| EEPROM, AT24C02D | $0.21 | 29,653 |
| M.2 Key M, TE 1-2199230-5 | $2.09 | 11,188 |
| DisplayPort, XDPF-0205-20S | $0.64 | 3,442 |
| Airband: SI4732 / ADL5350 / PSA4-5043+ | $2.73 / $5.65 / $2.17 | 2,601 / 1,806 / 3,996 |
| Handheld audio chip, ES8311 | $0.27 [A] | Not checked |

Prices without an [A] were read from LCSC data or DigiKey on 2026-12-24.

| Five boards [A] | Low | High |
|---|---:|---:|
| Parts, $210-260 per board | $1,050 | $1,300 |
| Bare 8-layer boards | $135 | $300 |
| Assembly | $240 | $600 |
| Shipping, duty, spares | $150 | $300 |
| **Total** | **about $1,600** | **about $2,500** |

That is $320-500 per board. It excludes modules, SSDs, cases, engineering reviews, lab tests and a likely second revision.

## 8. Plan to reduce risk

**Yes: build the radio section first as a small USB board.** Use an unmodified dev kit. It tests the newest part of the design for a fraction of the cost and carries over directly.

1. **Paper, no cost.** Write to NVIDIA about the EEPROM and open licensing. Get the Orin Nano data sheet. Ask the ADSBee vendor about product use.
2. **Dev kit tests.** Measure boot and peak power. Back up the EEPROM contents, then try blank and project-specific contents. This can stop the kit booting until it is restored, so have the recovery steps ready.
3. **Parts on the bench.** ADSBee m1421 dev kit with readsb. Pico 2 board as a USB sound card and serial port on stock JetPack. PoE evaluation board on PoE+ and 802.3bt switches.
4. **Small radio board, 4 layers.** Airband, ADS-B, microcontroller, handheld jack. Measure sensitivity beside a running dev kit, with gigabit, USB 3 and NVMe active.
5. **Full carrier.** Only after steps 2-4 pass and the reviews below are done.

Stop and rethink if step 2 shows the EEPROM blocks stock boot and you will not accept one flash, or if step 4 shows the Jetson masks the airband.

## 9. Riskiest assumptions

1. Stock firmware accepts an EEPROM without NVIDIA's content.
2. NVIDIA allows an open-source board with P3768 wiring.
3. The receivers stay sensitive next to a Jetson, gigabit Ethernet and PoE.
4. The PoE module works with real switches and its isolation satisfies a safety reviewer.
5. PoE+ can carry a boot before the 7 W mode is selected.
6. The m1421, four months old, performs as claimed and stays available.
7. Every handheld adapter passes audio and push-to-talk as expected.

## 10. What a human must review

| Area | What to check |
|---|---|
| High-speed layout | PCIe, USB 3, DisplayPort and Ethernet routing, stack-up, module power sequencing |
| PoE isolation and safety | Barrier spacing, 1500 V test, IEC 62368-1 class, grounding of the case and antennas, lightning and surge |
| RF | Rev C receiver, oscillator leakage, limiter, shielding, frequency plan |
| Handheld interface | Audio levels, isolation, push-to-talk timer |
| FCC | See below |

**FCC (47 CFR, not legal advice):**

- Evaluation kits may be sold before authorization to developers and integrators only, with set notices ([2.803](https://www.ecfr.gov/current/title-47/section-2.803)) [V]. A general product cannot use this.
- A finished product needs authorization as a digital device and as a 30-960 MHz receiver ([15.101](https://www.ecfr.gov/current/title-47/section-15.101)) [V].
- **Scanning matters:** a receiver that automatically scans and stops on signals needs full certification [V]. Firmware or bundled software that scans would probably trigger this [A].
- 1090 MHz reception is exempt from most Part 15 technical rules [V].
- A certified Wi-Fi card keeps its approval only with its approved antenna types [V].
- Outside the US the rules differ. The UK appears to restrict even listening to airband without permission [A].

## Sources

- NVIDIA: [Jetson downloads](https://developer.nvidia.com/embedded/downloads), [module adaptation and bring-up](https://docs.nvidia.com/jetson/archives/r39.2.2/DeveloperGuide/HR/JetsonModuleAdaptationAndBringUp/JetsonOrinNxNanoSeries.html), [EEPROM layout](https://docs.nvidia.com/jetson/archives/r39.2.2/DeveloperGuide/HR/JetsonEepromLayout.html), [firmware update](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/latest/update_firmware.html), [carrier file license thread](https://forums.developer.nvidia.com/t/127247), [boot failure without the EEPROM](https://forums.developer.nvidia.com/t/260522)
- Kernel settings: [36.x mirror](https://github.com/OE4T/linux-jammy-nvidia-tegra), [39.x](https://gitlab.com/nvidia/nv-tegra/3rdparty/canonical/linux-noble)
- Microcontroller: [TinyUSB example](https://github.com/hathach/tinyusb/tree/master/examples/device/cdc_uac2), [Si4732 programming guide AN332](https://www.skyworksinc.com/-/media/skyworks/sL/documents/public/application-notes/aN332.pdf)
- ADS-B: [m1090](https://pantsforbirds.com/product/adsbee-m1090/), [TT-SC1](https://www.aerobits.pl/product/tt-sc1/), [pingModule](https://uavionix.com/pingmodule/), [readsb](https://github.com/wiedehopf/readsb)
- Handheld: [Icom adapter](https://aircraftspruce.com/catalog/pnpages/11-17252.php), [PJ2+ manual](https://www.sportys.com/media/pdf/PJ2plus_Manual.pdf), [headset plug wiring](https://www.aircraftspruce.com/catalog/pdf/PM500EXInstall.pdf), [M8 connector](https://www.sameskydevices.com/product/interconnect/connectors/circular-connectors/cdm805-08a-fp-f011-67)
- FCC: [antenna connector limit, 15.111](https://www.ecfr.gov/current/title-47/section-15.111), [modules, 15.212](https://www.ecfr.gov/current/title-47/section-15.212)
