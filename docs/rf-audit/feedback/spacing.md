# Trace spacing · all 20 areas in markup 3

[Main findings](README.md) · [Numbered map, panel 3](review.svg) · [Box coordinates and closest pairs](image3-boxes.csv) · [Parallel lengths](parallel.csv) · [Track and via distances](proximity.csv) · [Sensitive pads and tracks](sensitive.csv)

**Work from the signal's role and its return path.** A switch next to a sensitive analog input, a long clock beside data, and a pair of status LEDs deserve different treatment. Measurements below are nominal copper-edge gaps in mm. Boxes locate the concern. Full parallel lengths can extend outside a box. Unless specified, the observations are on B.Cu.

## First review

| ID and boxes | Confirmed geometry | What to investigate |
|---|---|---|
| S1 · 1 | The `ATT_OUT` via at (144.80, 121.14) clears `SW_VDD` by **0.166** near (145.20, 121.54). `LOW_GAIN_F` and `SW_VDD` parallel at 0.200 for 1.50. | Under SH1 check attenuator isolation in both gain states, bypass at U9/U10 and noise during switching. The two `ATT_OUT` transitions already have ground vias joining both main inner regions within 1.01 mm. Separate the supply escape where room allows. |
| S2 · 2, 6, 8 | `3V3_R` to `SW_VDD` via gap 0.200. `3V3_R` and `LOW_GAIN_F` parallel for 5.38 at 0.700, x 146.30 and 147.30. The later track-to-via gap is 0.300. | Keep the shield wall crossing clear and review coupling to the LO and IF networks first. A larger spacing is useful only if those paths and their returns stay short. |
| S3 · 4, 7 | `M_SUTX` and `3V3_A` run at 0.550 for 3.35, y 127.60–130.95, with no In2 fill under the serial trace. `C5_RXD` to `3V3_A` is 0.549 at the next bend. | Start with [R1 and R2](README.md). The reference gap merits attention even if the two lines are spread apart. Preserve U24's top-side exclusion areas. |
| S4 · 10, 11 | `SCL` and `SDA` approach 0.366 over 2.263 on the diagonal. `SCL` runs at 0.70 from `CLK_32K` for 4.40. Back SCL projects across both crystal leads at (141.50, 145.40) and (142.36, 145.40) with intervening planes. | On **F.Cu**, U8.3 `XB` and U8.4 `SCL` have a fixed 0.150 pad gap. The free traces reach 0.182 over 0.566 near (142.5, 145.0). Examine a different SCL escape while keeping XA/XB short. Test crystal startup, frequency shift and spurs during bus activity. |
| S5 · 12, 16 | `I2S_BCLK` and `I2S_DIN` run at 0.250 for **8.10**, x 148.00–156.10. `I2S_DIN` and `I2S_FS` run at 0.200 for **5.88**, x 150.67–156.55. Their centerlines are at y 158.70, 159.15, 159.55. The `CLK_32K` via at (150.55, 158) clears BCLK by 0.300. | Spread these independent signals where that preserves In2 ground. Check timing, crosstalk, emissions and the number of transitions. Each audio net has four vias. A GND via is within 1.61 mm of each. [Projection and clock measurements](../results.md#clocks-and-data) show ground beneath these runs except local via clearances. |

**Two more front-side spots** deserve the same scrutiny as S1. The `LOW_GAIN` via at (151.30, 143.10) clears L12.2 on `IF_HI` by 0.198. `LOW_GAIN_F` near (139.15, 125.94) clears C15.2 on `MIX_RF` by 0.205. Review the gain-control transitions near the high-impedance IF and mixer before increasing general bus spacing.

## Next review

| ID and boxes | Confirmed geometry | What to investigate |
|---|---|---|
| S6 · 3, 9 | `C5_EN` and `C5_BOOT_N` run at 0.270 over 7.54, y 129.23–136.77. Their escape reaches 0.173 track-to-via. The same nets approach to 0.162 between vias at (109.20, 156.90) and (108.90, 156.20) in box 15. `C5_BOOT_N` and `ADSB_SYNC` run at 0.500 for 6.40. | Review boot and reset margins during programming, power ramp and concurrent radio activity. `ADSB_SYNC` changes reference between ground and +3V3. The [current firmware](../../../firmware/main/main/main.cpp) drives it low to avoid bootloader entry. Check the level during reset. |
| S7 · 13, 15, 19 | `ADSB_RXD` to `C5_RXD` reaches 0.500. `ADSB_TXD` to an SDA via reaches 0.166. `ADSB_RXD` to an SDA via reaches 0.600. | Review UART and I²C edge rates through the mixed-reference region, leaving room at the vias. Separate the routes in conjunction with R2–R3. |
| S8 · 5, 14 | Only `5V_R` appears as a non-ground routed track in 5. Only `SDA` appears in 14, with a nearby +3V3 via. | A single trace has two visible edges. Inspect the `5V_R` edge corridor, then the separate SDA return issue. SDA travels 11.184 mm above +3V3 and 7.932 mm above +5V. |
| S9 · 17, 18 | `I2S_DIN` clears the `LOW_GAIN` via by 0.300. `RADIO_RST_N` clears an LED4 via by 0.293. | Review false resets or gain changes in fault and LED blink modes. Move an unrelated via if the control margin is poor. |
| S10 · 20 | LED2 and LED1 parallel at 0.400 for 5.90. This large box also includes the S3 fanout for clocks, serial, reset and I²C. | Separate adjustable parallel runs after clock and return paths are settled. Preserve short pin escapes. LED-to-LED spacing is low priority. |

## Limits of the comparison

* 15 B.Cu straight segment pairs on eight distinct net pairs meet a screening filter of at least 2 mm parallel overlap and at most 0.50 mm gap. Some rows describe different segments of the same run. These values set the display filter in panel 3. The project minimum copper clearance remains 0.15 mm.
* The box search clips centerlines and selects via centers inside each approximate rectangle. It excludes GND, same-net pairs and pads. [Proximity](proximity.csv) extends the search across the board to 1 mm. [Sensitive neighbors](sensitive.csv) adds pads for RF, IF and clock paths versus digital/control nets, `BUCK_SW` and `SW_VDD`. Distances can span intervening copper. GND fill along a midpoint alone cannot establish shielding.
* **Keep USB together.** The 20.717 mm parallel F.Cu run at 0.20 mm gap on `USB_DP_C` and `USB_DM_C` is deliberate. The [existing calculation](../results.md#usb-and-power) estimates 90.2 Ω with its assumed mask. Check the differential impedance, ESD escape, local VBUS bypass at U20 and eye against the [USB guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html#usb).
