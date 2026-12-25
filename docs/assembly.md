# Assembly and first checks

## Solder J1

Skip this if the assembler fitted it.

1. Put the socket on the **bottom**, the side marked FIT SOCKET THIS SIDE.
2. Solder one corner pin from the top. Check that the socket is flat and square.
3. Solder the opposite corner, check again, then solder the rest.

Do not wash the board or let flux reach the small hole on top of U1. That hole is how the sensor sees the air.

## Multimeter checks

Do these with the board off the computer and nothing connected. The expected values are calculated from the schematic. No one has measured a real board yet.

| Measure between header pins | Expect |
|---|---|
| 1 and 17 | Near 0 Ω, both are 3.3 V |
| 6 and 39 | Near 0 Ω, both are ground |
| 1 and 6 | Not a short. The reading may climb as the capacitors charge. |
| 2 and 1, 2 and 6 | Open. The 5 V pins connect to nothing. |
| 4 and 1, 4 and 6 | Open |
| 3 and 5 | Not a short |
| 3 and 6, 5 and 6 | Not a short |
| 11, 13 and 15, each to 1 and to 6 | Open. The GPIO pins connect to nothing. |

If 3.3 V and ground are shorted, or a 5 V or GPIO pin connects to anything, do not fit the board. Look for solder bridges first.

## Fit the board

1. Shut the computer down and unplug it.
2. Find pin 1 on the computer's header and line it up with the pin marked 1 on the board. Getting this wrong can put 5 V on the board.
   - **Raspberry Pi 5:** the board covers the Pi. It does not hang off the edge.
   - **Jetson Orin Nano:** the board points outwards and hangs off the edge. It does not cover the module or its fan. Support the free edge, because only the socket holds it.
3. Check from the side that no pin is outside the socket and that nothing under the board touches it, such as a cooler.
4. Press it down evenly.

Continue with [bring-up.md](bring-up.md).
