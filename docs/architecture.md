# Architecture

## The node

Two independent receive chains share one Raspberry Pi 5. Neither transmits.

| Chain | Band | Program | Output |
|---|---|---|---|
| Aircraft positions | 1090 MHz | [readsb](https://github.com/wiedehopf/readsb) | Map at `/tar1090`, data on local network ports |
| Tower radio | 118-137 MHz AM | [RTLSDR-Airband](https://github.com/rtl-airband/RTLSDR-Airband) | MP3 files |

Each program opens its receiver by serial number, so the USB port and start order do not matter. If one chain stops, the other keeps running.

The sensor board is a third, separate piece. The receivers do not need it.

Sensor board Rev C carries its own tower radio, which replaces the second USB receiver. It works differently: `tower_radio.py` sets the oscillator and the receiver chip over I2C and records one channel at a time over I2S. RTLSDR-Airband cannot use it. Rev C is not ready to order.

## The sensor board's software

The board has two devices on one I2C bus: the BME280 sensor at 0x76 and the TCA9536 expander at 0x41. The bus is number 1 on a Raspberry Pi 5 and 7 on a Jetson Orin Nano. `software/host.py` picks it from the computer's model name and lists the sources.

`shutdown_button.py` runs as a service. It reads the button ten times a second and runs `systemctl poweroff` after a one-second hold. It only reads the expander, so it cannot disturb the lights. It ignores a button that is already down when it starts, so a stuck button cannot shut the computer down at every boot. If the board stops answering, it logs that once and keeps trying.

## The board files

```mermaid
flowchart LR
    P[parts.json] --> G[make generate]
    L[layout.py] --> G
    G --> K[KiCad files]
    K --> C[make check]
    P --> C
    K --> E[make export]
    K --> I[make images]
    E --> B[build/]
    I --> D[docs/images/]
```

The `BOARD` setting picks the board: `make generate BOARD=rev-c`. Without it, commands work on Rev B. `make check` always checks all three.

`parts.json` says what the parts are and what connects to what. `scripts/layout.py` says where things go. The KiCad files are generated from both and committed, so anyone can open them without running anything.

| Script | Does |
|---|---|
| `parts.py` | Loads `parts.json` |
| `layout.py` | Positions, tracks, labels, design rule values |
| `layout_rev_c.py` | The same for Rev C, as changes to `layout.py` |
| `carrier_parts.py`, `carrier_case.py`, `carrier_render.py` | The carrier unit's contents, its case and fit check, and its pictures |
| `layout_radio.py`, `airband_block.py` | The USB radio board, and the airband receiver as a block that other boards can reuse |
| `radio_budget.py` | Calculates the airband receiver's gain, noise, filters and 50 Ω track |
| `schematic.py`, `board.py`, `generate.py` | Write the KiCad files |
| `kicad.py` | Runs `kicad-cli` |
| `compare.py` | Lists every physical difference between two boards |
| `validate.py` | The checks behind `make check-board` |
| `export.py`, `images.sh` | Write `build/` and `docs/images/` |

KiCad runs in a container pinned by digest in the `Makefile`. Your own KiCad version does not affect the result.

`compare.py` was used to show that moving Rev A from KiCad 7 to KiCad 9 changed nothing. To repeat that, compare the board at the `sensor-board-rev-a` tag with the one in the commit "Move the sensor board to KiCad 9.0.9".
