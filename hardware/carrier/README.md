# Carrier unit

> **Layout proposal, not a board design.** The carrier has no schematic and no board layout yet. This folder shows that everything fits, and gives the board design its sizes. Nothing has been built, printed or tested.
>
> It receives only, and it is not certified. Do not use it for navigation, for separating aircraft, or for anything else where safety depends on it.

One unit that replaces NVIDIA's developer kit. You bring a Jetson Orin Nano module with its heatsink and fan, and an SSD. Everything else is on two boards that plug together.

![Front of the unit](../../docs/images/carrier-front.jpg)

| | Size, mm |
|---|---|
| Whole unit | 116.5 x 95.1 x 62.5 |
| NVIDIA's developer kit alone | 103 x 90.5 x 34.8 |
| Carrier board | 110 x 90 |
| Radio deck | 100 x 68.5 |

## How it stacks

![The unit taken apart](../../docs/images/carrier-exploded.jpg)

From the top:

1. **Cover.** Air enters above the fan and leaves through the sides. The handheld jack is mounted in the front wall.
2. **Carrier.** Jetson module, heatsink, fan, Power over Ethernet and all ports. The SSD and Wi-Fi card are underneath.
3. **Radio deck.** Tower radio, ADS-B and the handheld circuit. **It faces down,** so its ground layers lie between the receivers and the Jetson.
4. **Tray.**

![Without the cover](../../docs/images/carrier-open.jpg)

### Plugging the boards together

One 2 x 10 header with 2.54 mm pitch joins the boards. No cable, no tools.

| | Part | Height |
|---|---|---|
| On the radio deck | Samtec TSW-110-07-T-D header | 2.54 mm |
| Under the carrier | Samtec SSW-110-01-T-D socket | 8.51 mm |

- **Alignment.** Four 11 mm spacers on the carrier drop onto the deck's holes. The connector pair is 11.05 mm high.
- **No wrong way round.** One pin is left out and its hole is blocked. Turned around, the deck's holes still match, but the connector is then at the other end and the boards cannot close.
- **Swapping.** Remove four screws and pull. The deck can also run on its own over USB on the bench.

| Pins | Signal |
|---|---|
| 4 | 5 V |
| 8 | Ground, next to the USB pair and spread over the connector |
| 2 | USB 2.0 data |
| 3 | Reset, boot mode, "deck present" |
| 2 | Spare |
| 1 | Key, no pin |

The handheld wiring stays off this connector. It is isolated from both boards, so it runs straight from the jack to the deck.

## Ports

![Back of the unit](../../docs/images/carrier-back.jpg)

| Where | What |
|---|---|
| Back | Power jack, Ethernet with PoE, three USB-A, DisplayPort, USB-C for flashing |
| Front | Antennas for 118-137 MHz and 1090 MHz, handheld jack |
| Inside | SSD (M.2 2280), Wi-Fi (M.2 2230) |

- **Video** is drawn as DisplayPort. HDMI waits for the [adapter test](../../docs/radio-board-test-plan.md#5-displayport-to-hdmi).
- **Left out to save space:** the developer kit's 40-pin header and two camera connectors. Say so before the schematic if you need them.
- **Handheld jack:** sized for Same Sky CDM809-08A-FW-F010-050-67, 8-pin M8 with wires, 445 in stock at DigiKey Japan with a 12-week lead time on 2026-12-24.

## What the radio deck needs

It is the [USB radio board](../radio-board/README.md) with these changes:

- The stack connector replaces the USB-C connector. A small USB connector for the bench can stay.
- A wire connector replaces the upright handheld jack.
- The receivers, microcontroller, push-to-talk cutoff, firmware and mounting holes stay as they are.

The pictures show today's radio board, without those changes.

![The radio deck from below](../../docs/images/carrier-below.jpg)

## What could go wrong

| Risk | Why | How we find out |
|---|---|---|
| **The Jetson drowns out the tower radio** | The deck is 11 mm from the carrier, and the SSD sits between them | The [noise test](../../docs/radio-board-test-plan.md), before ordering a carrier. Repeat it with the boards stacked. |
| **Heat** | The feasibility report estimates 26 W in the case in 15 W mode and 41 W in 25 W mode. This box is smaller than the one it assumed, and has only the Jetson's own fan. | Thermal test with a printed case. A case fan would need more room. |
| SSD and radio deck warm each other | They face each other | The same test |
| Handheld wires pass the PoE module | Isolation and noise | Review of the wire route |
| Wi-Fi beside the 1090 MHz receiver | The Wi-Fi antennas must go inside the cover | ADS-B message count with Wi-Fi busy |

If the noise test fails, the stack still helps: only the radio deck moves, on a cable. The carrier stays as it is.

## Files

| File | What it is |
|---|---|
| `tray.stl`, `cover.stl` | Ready to print. The cover prints upside down. |
| `cover-markings.stl` | The logo and labels, for a second color. Without it they are 0.6 mm recesses. |
| `tray.step`, `cover.step` | For other CAD programs |

All are written by [`scripts/carrier_case.py`](../../scripts/carrier_case.py). To change the case, edit that file or `scripts/carrier_parts.py` and run `make case check-case`. The fit check compares every part with the case and with every other part. The radio deck's holes and connectors come from its board layout.

**Printing:** PETG or ASA, not PLA, which softens at these temperatures. Hardware: four M3 heat-set inserts in the tabs and two in the rear posts, four M3 x 11 mm spacers, and M3 screws. **Don't print it as a final part:** the carrier's size will change with its layout.

The Jetson, heatsink and connector models are simplified and measured from NVIDIA's drawings, to about 0.3 mm. Fan blades, fins and the chips on the carrier are stand-ins.

## Next steps

1. Carrier schematic: module socket, power, PoE, USB hub, Ethernet, SSD, Wi-Fi, video and the stack connector.
2. Radio deck revision with the stack connector.
3. Carrier layout, 8 layers. PCIe, USB 3 and the power supplies need a review by an engineer who does this work.
4. Noise test with the current radio board, then order.
