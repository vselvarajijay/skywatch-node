# Sensor board, Rev C

> **Not ready to order.** An RF engineer must review the radio first. See [rf-review.md](rf-review.md). The board passes KiCad's rule checks. It has not been manufactured, tested on hardware, or reviewed by an electrical engineer.

Rev B with a receive-only tower radio added, 118-137 MHz AM. For the Raspberry Pi 5 only. It is 65 x 56.5 mm with 4 layers, 1.6 mm FR-4. Rev B is unchanged and stays in [../sensor-board](../sensor-board).

![Top of sensor board Rev C](../../docs/images/rev-c-board-top.png)

*Rendered from the KiCad files. J1, SW1, U5, U6, FL1 and the shield show only pads where KiCad has no 3D model.*

| File | What it is |
|---|---|
| `parts.json` | Every part, part number and connection. Edit this one. |
| `routing.json` | The connecting tracks and vias, written by an automatic router. The RF tracks are placed by hand in `scripts/layout_rev_c.py`. |
| `skywatch.kicad_sym`, `skywatch.pretty/` | Symbols and footprints KiCad does not have, drawn from the datasheets |
| `pi_sensor_board.kicad_*` | Written by `make generate BOARD=rev-c`. Do not edit by hand. |
| `rf-review.md` | Budget, open questions and expected measurements for the reviewer |
| `builder-notes.txt` | Goes to the board maker with the export |

To change the board, edit `parts.json` or `scripts/layout_rev_c.py`, then run `make generate check images BOARD=rev-c`. After moving parts, the tracks in `routing.json` must be redone too. The check fails until they are.

[Schematic as PDF](../../docs/images/rev-c-schematic.pdf). How to use the radio is in [docs/tower-radio.md](../../docs/tower-radio.md).

## Header pins

| Header pin | Signal | Used for |
|---|---|---|
| 1, 17 | 3.3 V | Sensor, expander, lights |
| 2, 4 | 5 V | Radio, through its own regulator |
| 3, 5 | I2C | 0x11 receiver, 0x41 expander, 0x60 oscillator, 0x76 sensor |
| 12, 35, 38 | I2S clock, frame and data, GPIO 18, 19 and 20 | Radio audio |
| 6, 9, 14, 20, 25, 30, 34, 39 | Ground | Ground |

The expander's P3, spare on Rev B, holds the receiver in reset until software releases it.

## Design notes

- **No Jetson.** The board covers the space above the computer and uses the Pi's I2S pins and all four mounting holes.
- **Fit over the cooler.** J1 is a tall socket that puts the board about 16 mm above the Pi. Use four 16 mm M2.5 spacers. The Active Cooler is 13.7 mm tall by its drawing, and that includes its push pins. Raspberry Pi uses the same 16 mm spacing for its M.2 HAT+ above the cooler. The fit is worked out from drawings, not tried.
- **Antenna connector.** It sits on the edge above the Pi's USB-C and HDMI sockets. Check your cables and case.
- **Sensor.** The slot now turns below U1, and three of the four ground layers stop short of it. The radio is at the other end of the board. No one has measured how much of its heat reaches the sensor.
- **Power.** The radio draws roughly 0.1 A from 5 V, an estimate. It stays powered while a shut-down Pi is still plugged in.
- **Digital audio.** The Si4732 sends I2S itself, so no audio converter is needed. The Pi supplies the audio clocks, and the Si5351A supplies the 32.768 kHz clock the receiver needs in this mode.
- **Not from LCSC.** J1, U6, FL1 and SH1 were in stock at DigiKey on 2026-12-24. An assembler that buys from LCSC needs them supplied, or you fit them yourself. The shield's cover, BMI-S-203-C, is a separate part that is not in the BOM.
- **Reference design.** [R909-SDR](https://github.com/Nobcha/R909-SDR) gave the idea of a mixer in front of an Si4732. It is under GPL-3.0. No part of it is copied here.

## Accepted rule finding

The same single warning as on Rev B, about U1's SDO pin. See [the Rev B explanation](../sensor-board/README.md#accepted-rule-finding). There are no new ones.
