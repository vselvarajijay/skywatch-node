# Ordering the Skywatch receiver, Rev {revision}, from PCBWay

> **Do not order yet if the RF review is still open.** The board passes KiCad's rules. It has not been built, tested, or reviewed by an electrical engineer. The open questions are in `rf-review.md`.

Nothing in this package places an order. You upload the files and choose the options below yourself. The names are those of [PCBWay's order form](https://www.pcbway.com/orderonline.aspx) as read on 2026-12-25. If the form has changed, ask PCBWay and do not guess.

## Files

| File | Upload it as |
|---|---|
| `gerbers.zip` | Gerber file. Holds the copper, mask, paste, silkscreen and outline layers and both drill files |
| `bom.csv` | BOM |
| `placement.csv` | Centroid file |
| `builder-notes.txt`, `renders/` | Extra files for the assembly |
| `schematic.pdf`, `rf-review.md` | Not for PCBWay. For your reviewer |

## Bare board

| Option | Choose |
|---|---|
| Board type | Single pieces |
| Size | {width} x {height} mm |
| Quantity | Your choice. 5 is the smallest |
| Layers | {layers} |
| Material | FR-4 |
| FR4-TG | TG 150-160 |
| Thickness | 1.6 mm |
| Min track/spacing | {spacing}/{spacing} mil |
| Min hole size | {hole:g} mm |
| Solder mask | Matte black |
| Silkscreen | White |
| Edge connector (gold fingers) | No |
| Surface finish | Immersion gold (ENIG) |
| Thickness of immersion gold | 1U" |
| Via process | Tenting vias |
| Finished copper | 1 oz |
| Inner copper | 1 oz |
| Remove product No. | Yes. Otherwise they print a number that could land on the logo |
| Customized services: Impedance control | **Tick it** |
| Customized services: Custom stackup | Leave it empty |

## Stackup and impedance

Use PCBWay's regular 4-layer stack for 1.6 mm with 1 oz copper outside and inside, [number 1 on their list](https://www.pcbway.com/multi-layer-laminated-structure.html):

| Layer | |
|---|---|
| F.Cu | 1 oz finished |
| Prepreg | 7628, {prepreg} mm after pressing, permittivity {permittivity} |
| In1.Cu, ground | 1 oz |
| Core | {core:g} mm |
| In2.Cu, ground and supplies | 1 oz |
| Prepreg | 7628, {prepreg} mm after pressing |
| B.Cu | 1 oz finished |

**The board was drawn for another maker's stack** with 0.21 mm of prepreg. There its {rf_track:.2f} mm antenna tracks come to {design_ohm:.0f} ohm. On PCBWay's stack we calculate {as_drawn_ohm:.0f} ohm as drawn, and {narrower_ohm:.0f} ohm if they are about {narrower:.2f} mm wide. So the impedance control is needed. Paste this into the order's notes:

> Impedance control: 50 ohm +/-10 %, single-ended coplanar with ground, on F.Cu, reference layer In1.Cu.
> It applies to the {rf_track:.2f} mm signal tracks on F.Cu that start at the edge connectors J2, J3 and J4 (nets ANT, ANT2 and ANT3), and to the {rf_track:.2f} mm tracks from J3 through the filters to U24.
> You may change the width of these tracks to reach 50 ohm. We calculate about {narrower:.2f} mm on your regular stack. Keep their middle lines where they are.
> Please send us the stackup, the new track width and the changed Gerber files for approval before production.

## Assembly

| Option | Choose |
|---|---|
| Assembly service | Turnkey, or Combo if PCBWay cannot buy a part and you send it |
| Board type | Single pieces |
| Assembly side | Top side |
| Unique parts | {unique} |
| SMD parts | {parts} |
| BGA/QFP parts | 0. Mention the three modules with pads underneath, U24, U40 and U41, and the leadless chip U5 |
| Through-hole parts | 0. The metal tabs of J1, the USB-C connector, go through the board |
| Accept alternatives made in China | No |
| Firmware loading, function test | No |

Also order **SH1's cover**, Laird BMI-S-203-C, and a **5 cm cable** with a U.FL plug at each end. Neither is soldered, so neither is in the BOM. See `builder-notes.txt`.

## Before you pay

1. The RF review is done and its changes are in this revision.
2. PCBWay has confirmed the stackup and the new track width, and you have looked at the changed Gerber files.
3. PCBWay has confirmed that U40 may hang over the bottom edge by about 6 mm.
4. You have checked their placement preview: pin 1 of every U part and of FL1 to FL3, and the direction of D31 to D34. The rotations are KiCad's and may need correcting.
5. Every part number in their quote is the one in `bom.csv`.
