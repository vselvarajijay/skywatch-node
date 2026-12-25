# Sensor board, Rev C

> **Kept for reference.** The [USB radio board](../radio-board/README.md) replaces Rev C for the RF review.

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
- **Two gain settings.** A handheld radio near the antenna can overload the receiver. Two switches put a 30 dB pad in the signal path before the IF amplifier, which is the first stage to overload. By calculation, a 5 W handheld can then be as near as about 40 m, against about 640 m at high gain. High gain is the default, and `tower_radio.py` changes it on strong signals. The expander has no free pin, so the receiver chip's spare output GPO2 controls it. [rf-review.md](rf-review.md#overload) has the numbers.
- **Fit over the cooler.** J1 is a tall socket that puts the board 16 mm above the Pi. Use four 16 mm M2.5 spacers. The gap to the Active Cooler is at least 2.3 mm:
  - The cooler's drawing gives 13.7 mm from its top to the tips of its push pins. The tips go through the Pi's board, so less than 13.7 mm stands above it.
  - No part or solder joint of this board is above the cooler on the underside. The only ones there are J1's body, whose joints are on top, and the two legs of J2. Both lie outside the cooler's outline. J2's legs are about 3 mm past its edge.
  - Raspberry Pi's [HAT+ specification](https://datasheets.raspberrypi.com/hat/hat-plus-specification.pdf) asks for at least 15 mm over the cooler and calls 16 mm ideal, or more if parts sit on the underside.
  - This comes from drawings. No one has tried it.
- **Airflow.** The board covers the cooler's fan, which draws air in from above. [Raspberry Pi tested](https://www.raspberrypi.com/news/heating-and-cooling-raspberry-pi-5/) a prototype M.2 HAT at the same 16 mm height: under sustained load the processor settled at about 64 °C, against 60 °C without it, and they report no throttling. Rev C should be similar, but it has not been tested, and a closed case will run hotter. If it runs too hot, use a taller stacking header and spacers.
- **Antenna connector.** It sits on the edge above the Pi's USB-C and HDMI sockets. Check your cables and case.
- **Sensor.** The slot now turns below U1, and three of the four ground layers stop short of it. The radio is at the other end of the board. But U1 sits above the cooler's fins, so expect it to read warmer than the air in the enclosure. No one has measured by how much.
- **Power.** The radio draws roughly 0.1 A from 5 V, an estimate. It stays powered while a shut-down Pi is still plugged in.
- **Digital audio.** The Si4732 sends I2S itself, so no audio converter is needed. The Pi supplies the audio clocks, and the Si5351A supplies the 32.768 kHz clock the receiver needs in this mode.
- **Not from LCSC.** J1, U6, FL1 and SH1 were in stock at DigiKey on 2026-12-24. An assembler that buys from LCSC needs them supplied, or you fit them yourself. The shield's cover, BMI-S-203-C, is a separate part that is not in the BOM.
- **Reference design.** [R909-SDR](https://github.com/Nobcha/R909-SDR) gave the idea of a mixer in front of an Si4732. It is under GPL-3.0. No part of it is copied here.

## Accepted rule finding

The same single warning as on Rev B, about U1's SDO pin. See [the Rev B explanation](../sensor-board/README.md#accepted-rule-finding). There are no new ones.
