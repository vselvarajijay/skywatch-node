# Ordering the board

This page is for Rev B. **Do not order Rev C yet.** An RF engineer has to [review it](../hardware/sensor-board-rev-c/rf-review.md) first.

Run `make check`, then `make export`. Order only if both succeed. The files are in `build/sensor-board-rev-b/`.

| File | Give it to |
|---|---|
| `gerbers.zip` | The board maker |
| `bom.csv`, `placement.csv` | The assembler |
| `builder-notes.txt` | Both. Paste it into the order comments. |
| `schematic.pdf` | You, for checking |

The BOM uses LCSC part numbers and the column names JLCPCB expects. No order has been placed with these files yet.

## Board settings

| Setting | Value |
|---|---|
| Size | 65 x 22 mm, square corners |
| Layers | 2 |
| Thickness | 1.6 mm FR-4 |
| Copper | 1 oz |
| Solder mask | Black, both sides |
| Silkscreen | White |
| Finish | Lead-free HASL or ENIG |
| Smallest track | 0.20 mm |
| Smallest drill | 0.30 mm |
| Assembly | Top side. J1 is on the bottom: have it assembled too, or solder it yourself. |

The 1 mm slot beside the sensor is part of the design. If the maker asks whether it is a mistake, it is not.

## Before you pay

**Stock.** All eight part numbers were in stock at LCSC on 2026-12-24. Check again.

**Placement preview.** Assemblers often define a part's zero rotation differently from KiCad, so parts can appear turned. With the header along the top edge, check that:

1. U1's pin 1 mark is at its upper-left corner.
2. The cathode of D1, D2 and D3 faces away from the header.
3. U2's pin 1 mark is at its lower-left corner.
4. SW1 sits square on its four pads.
5. J1 is on the bottom and centred on the two rows of holes. Pin 1 is the square pad.

Ask the assembler to correct anything that is wrong. Do not accept substitutes for U1, U2, J1 or SW1.
