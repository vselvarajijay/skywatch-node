# Sensor board, Rev B

A 65 x 22 mm, 2-layer, 1.6 mm FR-4 board for the 40-pin header of a Raspberry Pi 5 or Jetson Orin Nano Developer Kit. Jetson support is designed for, untested. It has not been manufactured or tested. KiCad 9.0.9 files.

| File | What it is |
|---|---|
| `parts.json` | Every part, part number and connection. Edit this one. |
| `pi_sensor_board.kicad_sch`, `.kicad_pcb` | Written by `make generate`. Do not edit by hand. |
| `pi_sensor_board.kicad_pro` | KiCad project with the design rules, also written by `make generate` |
| `sym-lib-table`, `fp-lib-table` | Where KiCad finds its own libraries |
| `skywatch-logo.svg` | The logo printed on the top, copied unchanged from the brand kit |
| `skywatch-aircraft.svg` | The aircraft in the flight track under the logo, its shape taken from the brand kit |
| `builder-notes.txt` | Goes to the board maker with the export |

Positions, tracks and labels are in `scripts/layout.py`. To change the board, edit `parts.json` or `layout.py`, then run `make generate check images`.

## Design notes

- **J1 is on the bottom.** All other parts are on top. Looking down at the finished board, header pin 1 is at the upper left, in the row nearer the middle of the board.
- **The slot beside U1 is intentional.** It limits the heat that reaches the sensor through the board. The top ground area stops short of it for the same reason.
- **I2C address 0x76.** U1's SDO pin is wired to ground. CSB is wired to 3.3 V, which selects I2C. Both follow the BME280 datasheet.
- **I2C expander.** U2, a TCA9536, drives the ADS-B and RADIO lights and reads the button. Its address is fixed at 0x41, clear of the sensor. It runs from 1.65 to 5.5 V and is rated to sink 25 mA per pin above 1.8 V. Each light needs about 1.3 mA.
- **Why not the PCA9536.** It has the same pinout, but its datasheet lists an erratum: some supply ramps can lock it up at power-on. The TCA9536 datasheet has no such note.
- **Lights are off at power-up.** The expander starts with every pin as an input with a weak pull-up to 3.3 V. The lights are wired from 3.3 V into the expander, so no current flows until software pulls a pin low. The expander keeps its state when the host restarts without losing power, so a light can stay on until software takes over.
- **No I2C pull-ups.** The host has them: 1.8 kΩ on Raspberry Pi, 2.2 kΩ on the Jetson.
- **Power.** The Jetson carrier board allows 0.1 A at 3.3 V for the whole header. This board needs roughly 5 mA with all lights on. This is an estimate.
- **Lights.** About 1.3 mA each. This is an estimate from 3.3 V, a 2.0 V LED and 1 kΩ.
- **Button.** R4 holds the line high, C3 smooths contact bounce, and R5 limits the current if the expander pin is ever set as an output by mistake.
- **Square corners.** The Raspberry Pi's own corners have a 3 mm radius, so this board's two outer corners stick out past them by about 1.2 mm. Check that a tight case has room.
- **Black board, white print.** Black is the closest standard colour to the brand's ink, #11131C. Tracks are harder to see through black than through green, so inspection and repair need better light.
- **5 V and the GPIO pins are not used.**

## Fit on the Jetson

On the Raspberry Pi, pin 1 is in the row away from the board edge, so this board sits over the Pi. On the Jetson carrier board, pin 1 is in the row next to the edge. The same board therefore points outwards and overhangs the edge by roughly 15 mm, by estimate. That keeps it clear of the module's fan, but nothing except the socket holds it. This comes from the drawings in NVIDIA's specification, not from a fitted board.

## Accepted rule finding

`make check` accepts one electrical rules warning and fails on anything else.

KiCad warns that U1's SDO pin, which can be an output, is joined to a power symbol on the ground net. SDO is an output only when the BME280 is used over SPI. Here CSB selects I2C, and the datasheet says to tie SDO to ground to choose address 0x76. The exception names these two pins only, in `ACCEPTED_ERC` in `scripts/validate.py`.

## Datasheets

- [BME280](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf)
- [TCA9536](https://www.ti.com/lit/ds/symlink/tca9536.pdf)
- [PCA9536, not used, for its erratum in section 10.1](https://www.ti.com/lit/ds/symlink/pca9536.pdf)
- [TS-1187A button](https://datasheet.lcsc.com/datasheet/pdf/56c8799ae5193945a16a1ffbe378246a.pdf?productCode=C318884)
- [KT-0603R LED](https://datasheet.lcsc.com/datasheet/pdf/011ec3e8cb1e825f6961d29bc4db4c7a.pdf?productCode=C2286)
- [PM254 socket](https://datasheet.lcsc.com/datasheet/pdf/3dc9272107bea756a62f4dd32ca552bb.pdf?productCode=C2897421)
- [Jetson Orin Nano carrier board specification, SP-11324-001](https://developer.nvidia.com/downloads/assets/embedded/secure/jetson/orin_nano/docs/jetson_orin_nano_devkit_carrier_board_specification_sp.pdf)
- [Raspberry Pi HAT mechanical drawing](https://github.com/raspberrypi/hats/blob/master/hat-board-mechanical.pdf)
