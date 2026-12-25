# Sensor board, Rev A

A 65 x 22 mm, 2-layer, 1.6 mm FR-4 board for the Raspberry Pi 40-pin header. It has not been manufactured or tested. KiCad 9.0.9 files.

| File | What it is |
|---|---|
| `parts.json` | Every part, part number and connection. Edit this one. |
| `pi_sensor_board.kicad_sch`, `.kicad_pcb` | Written by `make generate`. Do not edit by hand. |
| `pi_sensor_board.kicad_pro` | KiCad project with the design rules, also written by `make generate` |
| `sym-lib-table`, `fp-lib-table` | Where KiCad finds its own libraries |
| `builder-notes.txt` | Goes to the board maker with the export |

Positions, tracks and labels are in `scripts/layout.py`. To change the board, edit `parts.json` or `layout.py`, then run `make generate check images`.

## Design notes

- **J1 is on the bottom.** All other parts are on top. Looking down at the finished board, header pin 1 is at the upper left, in the row nearer the middle of the board.
- **The slot beside U1 is intentional.** It limits the heat that reaches the sensor through the board. The top ground area stops short of it for the same reason.
- **I2C address 0x76.** U1's SDO pin is wired to ground. CSB is wired to 3.3 V, which selects I2C. Both follow the BME280 datasheet.
- **No I2C pull-ups.** Raspberry Pi boards already have 1.8 kΩ on GPIO2 and GPIO3.
- **Lights.** About 1.3 mA each. This is an estimate from 3.3 V, a 2.0 V LED and 1 kΩ.
- **Button.** R4 holds the line high, C3 smooths contact bounce, and R5 limits the current if the GPIO is ever set as an output by mistake.
- **5 V is not used.**

## Accepted rule finding

`make check` accepts one electrical rules warning and fails on anything else.

KiCad warns that U1's SDO pin, which can be an output, is joined to a power symbol on the ground net. SDO is an output only when the BME280 is used over SPI. Here CSB selects I2C, and the datasheet says to tie SDO to ground to choose address 0x76. The exception names these two pins only, in `ACCEPTED_ERC` in `scripts/validate.py`.

## Datasheets

- [BME280](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf)
- [TS-1187A button](https://datasheet.lcsc.com/datasheet/pdf/56c8799ae5193945a16a1ffbe378246a.pdf?productCode=C318884)
- [KT-0603R LED](https://datasheet.lcsc.com/datasheet/pdf/011ec3e8cb1e825f6961d29bc4db4c7a.pdf?productCode=C2286)
- [PM254 socket](https://datasheet.lcsc.com/datasheet/pdf/3dc9272107bea756a62f4dd32ca552bb.pdf?productCode=C2897421)
- [Raspberry Pi HAT mechanical drawing](https://github.com/raspberrypi/hats/blob/master/hat-board-mechanical.pdf)
