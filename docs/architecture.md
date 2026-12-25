# Architecture

## The node

Two independent receive chains share one Raspberry Pi 5. Neither transmits.

| Chain | Band | Program | Output |
|---|---|---|---|
| Aircraft positions | 1090 MHz | [readsb](https://github.com/wiedehopf/readsb) | Map at `/tar1090`, data on local network ports |
| Tower radio | 118-137 MHz AM | [RTLSDR-Airband](https://github.com/rtl-airband/RTLSDR-Airband) | MP3 files |

Each program opens its receiver by serial number, so the USB port and start order do not matter. If one chain stops, the other keeps running.

The sensor board is a third, separate piece. The receivers do not need it.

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

`parts.json` says what the parts are and what connects to what. `scripts/layout.py` says where things go. The KiCad files are generated from both and committed, so anyone can open them without running anything.

| Script | Does |
|---|---|
| `parts.py` | Loads `parts.json` |
| `layout.py` | Positions, tracks, labels, design rule values |
| `schematic.py`, `board.py`, `generate.py` | Write the KiCad files |
| `kicad.py` | Runs `kicad-cli` |
| `compare.py` | Lists every physical difference between two boards |
| `validate.py` | The checks behind `make check-board` |
| `export.py`, `images.sh` | Write `build/` and `docs/images/` |

KiCad runs in a container pinned by digest in the `Makefile`. Your own KiCad version does not affect the result.

`compare.py` was used to show that moving Rev A from KiCad 7 to KiCad 9 changed nothing. To repeat that, compare the board at the `sensor-board-rev-a` tag with the one in the commit "Move the sensor board to KiCad 9.0.9".
