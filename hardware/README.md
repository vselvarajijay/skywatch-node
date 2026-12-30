# Hardware, Rev D

> **Do not order yet.** The board passes KiCad's electrical and design rules with no exceptions. It has not been manufactured, tested on hardware, or reviewed by an electrical engineer, and the [RF review](rf-review.md) comes first.

![Bottom of the board with tracks and vias highlighted in gold](../docs/images/board-bottom.png)

64 x 88 mm, 4 layers, matte black, all parts on the top. [Schematic (PDF)](../docs/images/schematic.pdf).

## Following a connection

The [masked front](../docs/rf-audit/after/mask-top.png) and [back](../docs/rf-audit/after/mask-bottom.png) show the silkscreen. The [layout report](../docs/rf-audit/results.md) compares each copper layer and documents the remaining engineering checks.

The [top](../docs/images/board-top.png) and bottom renders highlight tracks in gold. A gold ring at the end of a track marks a via, a plated hole that carries the connection to another layer. Power and ground can connect through broad areas of copper.

Download [board-copper.svg](../docs/images/board-copper.svg) and open it in a browser. Click a pad, track or via to highlight the whole net. All four layers face the same way so you can match up the holes. Purple pads are intentionally unused. On the schematic, matching net labels connect even when the wires are drawn separately.

The [populated board render](../docs/images/board-assembled.jpg) shows all 164 fitted components, with the SMA jacks on the left. It combines 152 KiCad models with 12 illustrative models, including U24 and U41. The [board in the case](../docs/images/case-board.jpg) shows the approximate U.FL jumper path.

All four indicators use the same green LED. From top to bottom in the populated render, **RID** and **ADS-B** indicate recent drone and aircraft reports, **BLE** indicates a connected phone and **SYS** shows system status. The [firmware guide](../firmware/README.md#how-it-works) describes the timing and fault signals.

`make images` generates the highlighted copper views from the KiCad board. The populated render is a separate Blender illustration. The mask openings that reveal the gold tracks exist only in a temporary copy. `make export` uses the original board and mask.

## Receiver layout

```mermaid
flowchart LR
    A1[978 and 1090 MHz antenna] --> F[Amplifier, splitter, filters] --> M[ADSBee m1421] -- serial --> E
    A2[118-137 MHz antenna] --> V[Airband receiver] -- digital audio --> E
    A3[2.4 and 5 GHz antenna] --> J[Short cable] --> D[ESP32-C5, Remote ID and phones] <-- serial --> E
    D <-- Bluetooth LE --> P[Phone]
    U[USB-C] <-- data --> E
    U -- 5 V --> S[3.3 V supplies]
```

| Block | Part | What it does |
|---|---|---|
| Main controller | ESP32-S3-WROOM-1 | USB, and runs everything else. Its radio stays off |
| Drones and phones | ESP32-C5-WROOM-1U | Listens on Wi-Fi, 2.4 and 5 GHz, and Bluetooth, and connects to phones. A short cable joins the socket on the module to the connector at the top edge. |
| Aircraft | ADSBee m1421 | 1090 and 978 MHz from one antenna. A low-pass filter keeps phones and Bluetooth out, a PSA4-5043+ amplifier follows, then a splitter and one narrow filter for each band. |
| Voice | Si4732, ADL5350, Si5351A | 118-137 MHz AM, one channel at a time |
| Digital supply, 3.2 V | TLV62569 | Feeds the digital parts from USB-C's 5 V. Set to 3.19 V, as the ADS-B module takes no more than 3.3 V |
| Quiet 3.3 V | Two LP5907 | One for the voice receiver, one for the aircraft amplifier |

## Files

| File | |
|---|---|
| `parts.json` | The source of the design: every part, its number and what each pin connects to |
| `../scripts/layout.py`, `../scripts/airband_block.py`, `routing.json`, `airband-routing.json` | Where parts and tracks go |
| `skywatch_receiver.kicad_*` | Written by `make generate`. Do not edit by hand. |
| `parts-list.csv` | The shopping list, also generated |
| `builder-notes.txt` | Goes to the board maker with the files from `make export` |
| `kibot.yaml`, `order-template.md` | What `make export` writes, and the choices for the order form |

## Parts

[parts-list.csv](parts-list.csv) has every part number and, where there is one, its LCSC code. About $103 a board at one-piece prices read on 2026-12-25, of which the ADSBee module is $48. U6's $2.00 in that sum is an allowance and not a price we read. The third antenna connector and its socket were added after that and are not in it. The bare board, assembly, antennas and the short cable come on top.

## Order package

For a review without an order package, include `[no-fab]` in the tip commit message of a push to `main`. GitHub still runs the checks and skips the board package export and upload for that push.

`make export` has [KiBot](https://github.com/INTI-CMNB/KiBot) write the Gerber and drill files, the BOM and the placement file the way PCBWay asks for them. It adds pictures of the board and an `ORDER.md` with every option to choose, and packs them into `build/`. It stops if any part lacks a designator, a quantity or a manufacturer part number.

Pushing a version tag, for example `v0.1.0`, runs all checks on GitHub and then attaches the package to a release. A tag with a hyphen, for example `v0.1.0-rc1`, makes a pre-release. Nothing is ever ordered automatically.

## Antennas

Three SMA connectors on the board, for screw-on antennas:

| Connector | Edge | Antenna for |
|---|---|---|
| J3 | Top left | Aircraft, 978 and 1090 MHz |
| J2 | Top right | Airport voice, 118-137 MHz |
| J4 | Top center | Drones and phones: Wi-Fi and Bluetooth, 2.4 and 5 GHz |

The drone module only sends its signal out through a small socket on top of it, so a short cable goes from there to J5 on the board, and a track from J5 to J4. It is plugged in once, at assembly. **Without it the drone receiver hears almost nothing and phones may not connect.** The antenna built into the main controller is not used.

- A cable to an antenna on a window, mast or roof fits. Every dB lost in the cable is lost range.
- The board has no lightning protection. An outdoor antenna needs its own arrester and grounding.
- The board does not send power up the cable.
- A phone next to the receiver can disturb it. Try some distance.

## Case

**The images show the latest CAD. The saved STEP, STL and 3MF files still have side ports and do not fit this board.** The three top openings are 20 mm apart, center to center. Confirm antenna base dimensions, antenna clearance and jumper fit before making a case.

![The case, closed](../docs/images/case-front.jpg)

![Top edge viewed from outside, with airband, Remote ID and ADS-B/UAT from left to right](../docs/images/case-antennas.jpg)

![The board seated in the base with the Remote ID jumper above the module](../docs/images/case-board.jpg)

![The lid, board and base separated vertically](../docs/images/case-open.jpg)

*The plain blocks and short cable illustrate components missing from KiCad's 3D library. The module-side socket position and cable path are estimates.*

`make case-images` renders the CAD and current KiCad board together in Blender. It checks the three SMA axes against the openings and leaves all print files untouched.

The enclosure measures 71.6 × 101.8 × 16.1 mm excluding connectors. **No physical fit test yet.** `make check-case` checks the CAD against the board and its taller components. The ADSBee module height and room for the cable are allowances. The STEP volume comparison alone cannot detect a relocated cutout.

| Proposed build | |
|---|---|
| Material | Black PETG. Not carbon-filled or metal-filled, which would block the radio. |
| Settings | 0.2 mm layers, 4 walls, 0.4 mm nozzle. Both parts outer face down. Verify the top cutouts and support needs in the slicer. |
| Screws | Four M2.5 x 10 mm thread-forming screws for plastic, from the back |
| Cable | 5 cm, 50 ohm, with a U.FL plug (also sold as I-PEX MHF I) at each end, for 2.4 and 5 GHz |

To assemble: join the drone module and J5 with the cable, lay the board in the base, close the lid and screw it together. The U-shaped cut in the lid is the button: its tongue bends and a pin under it presses the switch, which turns the lights off and on. A stiff or brittle plastic may break there.

`scripts/case.py` draws the case and takes the positions of connectors, holes, lights and the button from the board's layout. `make case` rewrites the files, and `make case-a1` the one for the A1.

## Aircraft reception

Calculated, not measured. The module's own noise figure is not published, so the table shows a range.

| If the module's noise figure is | 4 dB | 8 dB | 12 dB |
|---|---|---|---|
| Whole receiver at 1090 MHz | 1.7 dB | 2.3 dB | 3.6 dB |

978 MHz comes out within 0.4 dB of these figures. Lower noise gives more range only until the horizon or a building is in the way, and only where radio noise from outside does not dominate.

## Simulation

`make simulate` runs parts of the circuit in ngspice, with the values and connections from `parts.json`: both airband filters, the pads, the crystal filter's matches, the aircraft input filter, the splitter, the digital supply's range, the capacitors on USB-C's 5 V, the reset delay and the USB-C pins. Filters are checked over 200 builds with random part tolerances. The simulation does not know the copper, and chips are plain resistances in it.

`python3 scripts/radio_budget.py` calculates the voice receiver's gain, noise and overload levels.

## Open points

- The case has not been printed. See [Case](#case).
- The board does not measure how much current the charger offers, and has no protection against more than 5.5 V on USB-C.
- Power use is an estimate, about 1.5 W. Some power banks switch off when little current is drawn.
- Phones connect through the antenna on J4, so it has to be fitted.
- How many drone messages does the ESP32-C5 miss while it serves phones? One radio does both.

## License

The hardware is licensed under [CERN-OHL-P-2.0](LICENSE). Copyright 2026 the skywatch-node [contributors](../CONTRIBUTORS.md). It comes without any warranty, see [NOTICE.txt](NOTICE.txt).

Two footprints in `skywatch.pretty`, `HRO_TYPE-C-31-M-12` and `ESP32-S3-WROOM-1`, are changed copies from the [KiCad libraries](https://www.kicad.org/libraries/license/) and stay under [CC-BY-SA 4.0](CC-BY-SA-4.0.txt). [LICENSING.md](../LICENSING.md) has the details.

If you change the design and pass it on, add your changes to [CHANGES.txt](CHANGES.txt). CERN's [guide](CERN-OHL-P-2.0-guide.pdf) explains how.
