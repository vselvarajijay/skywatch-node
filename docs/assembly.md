# Assembly and first checks

## Solder J1

Skip this if the assembler fitted it.

1. Put the socket on the **bottom**, the side marked FIT SOCKET THIS SIDE.
2. Solder one corner pin from the top. Check that the socket is flat and square.
3. Solder the opposite corner, check again, then solder the rest.

Do not wash the board or let flux reach the small hole on top of U1. That hole is how the sensor sees the air.

## Multimeter checks

Do these with the board off the Pi and nothing connected. The expected values are calculated from the schematic. No one has measured a real board yet.

| Measure between header pins | Expect |
|---|---|
| 1 and 17 | Near 0 Ω, both are 3.3 V |
| 6 and 39 | Near 0 Ω, both are ground |
| 1 and 6 | Not a short. The reading may climb as the capacitors charge. |
| 2 and 1, 2 and 6 | Open. The 5 V pins connect to nothing. |
| 4 and 1, 4 and 6 | Open |
| 3 and 5 | Not a short |
| 3 and 6, 5 and 6 | Not a short |
| 11 and 1 | About 11 kΩ, R4 and R5 in series |
| 11 and 6, button held down | About 1 kΩ, R5 alone |
| 13 and 6, 15 and 6 | Not a short |

If 3.3 V and ground are shorted, or a 5 V pin connects to anything, do not fit the board. Look for solder bridges first.

## Fit the board

1. Shut the Pi down and unplug it.
2. Line up J1 with all 40 pins. Pin 1 is at the end nearer the corner of the Pi. The board covers the Pi, it does not hang off the edge.
3. Check from the side that no pin is outside the socket and that nothing under the board touches it, such as a cooler.
4. Press it down evenly.

Continue with [bring-up.md](bring-up.md).
