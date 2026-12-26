# Edge stitching · first two rows

The [previous trial](returns.md) at `0d36219` left long gaps beside the east and south edges. This step adds 23 locked GND vias where the main ground regions already overlap on all four layers. The comparison isolates the effect of these two rows. It leaves the circuit, signal routing, parts, connector positions, holes for mounting and zone outlines unchanged.

![Ground return coverage before and after adding two rows of ties](edge-returns.svg)

## What changed in the copper

- **East** · 11 centers at x = 163 mm. The y coordinates are 141.2, 143.2, 147.2–159.2 in 2 mm steps, 171.8 and 173.8 mm. The gaps leave room for FB4 and J1.
- **South** · 12 centers at y = 180 mm, x = 135–157 mm in 2 mm steps, outside the U40 antenna region and H2 boss.
- All new barrels use the existing 0.60 mm land and 0.30 mm drill. Each center is 1 mm inside the edge. The [regression](../../tests/kicad/test_return_paths.py) checks copper around each new via on every layer.

| Measure | Previous trial | Two rows added |
|---|---:|---:|
| GND vias | 375 | 398 |
| GND ties joining the largest regions on both inner layers | 321 | 344 |
| GND ties joining the largest regions on all four layers | 276 | 299 |
| GND vias within 2 mm of an edge | 26 | 49 |
| Largest east / south gap, including spans to corners | 45.56 / 46.40 mm | 23.14 / 17.40 mm |
| Largest north / west gap | 7.95 / 28.70 mm | 7.95 / 28.70 mm |
| Maximum sampled distance to a GND via center | 13.73 mm | 10.11 mm |

Edge gaps are distances between projected centers in the 2 mm edge band, including the ends. Coverage uses 89,749 points on a 0.25 mm grid excluding mounting bores. The 4 and 8 mm color bands illustrate spacing. They are not RF acceptance criteria. The farthest remaining sample at (117.375, 160.875) mm lies over the In2 supply. Adding a ground via there would cut the power copper and miss a direct return to the main In2 ground fill.

## Verification

The [geometry comparison](edge-copper/geometry.txt) reports 23 additions, all GND vias. The stored zone fill polygons match before drilling. The [ERC](edge-copper/erc.json) and [DRC with schematic parity](edge-copper/drc.json) reports include all severities. No errors, warnings, exclusions, unconnected items or parity differences were reported. These tests do not measure coupling or receiver sensitivity.

| Layer | Before | After adding 23 ties |
|---|---|---|
| F.Cu | [Before](copper/skywatch_receiver-F_Cu.svg) | [After](edge-copper/skywatch_receiver-F_Cu.svg) |
| In1.Cu | [Before](copper/skywatch_receiver-In1_Cu.svg) | [After](edge-copper/skywatch_receiver-In1_Cu.svg) |
| In2.Cu | [Before](copper/skywatch_receiver-In2_Cu.svg) | [After](edge-copper/skywatch_receiver-In2_Cu.svg) |
| B.Cu | [Before](copper/skywatch_receiver-B_Cu.svg) | [After](edge-copper/skywatch_receiver-B_Cu.svg) |
