# Parts and cost, USB radio board Rev A

**Do not order yet.** The [RF review](rf-review.md) comes first.

Prices are for one piece, in US dollars, read on 2026-12-24. LCSC figures come from a public copy of its catalogue, not from LCSC's own pages. Check price and stock again before ordering.

## Five boards

| Item | Cost | Basis |
|---|---:|---|
| Parts, $108.75 a board | $544 | The table below, at one-piece prices |
| Spare small parts and minimum quantities | $60 | Estimate |
| Bare boards, 4 layers, black, ENIG, controlled impedance | $60-120 | Estimate, no quote |
| Assembly of about 195 parts on one side | $150-300 | Estimate, no quote |
| Shipping and duty | $60-120 | Estimate |
| **Total** | **about $870-1140** | |

Not included: review, test equipment, antennas, cables, the case and the dev kit. The bench also needs an M8 8-pin A-coded male cable, such as Phoenix Contact 1404137, about €44 at Bürklin.

**Least certain supply:** 95 pieces of J2/J3 at LCSC, and U24, whose maker shows neither a stock count nor a lead time.

## Parts

| References | Value | Part number | Buy from | Stock | Each | Per board |
|---|---|---|---|---:|---:|---:|
| U24 | ADSBee m1421 | Pants for Birds ADSBEE-M1421 | pantsforbirds.com | not shown | 48.00 | 48.00 |
| J6 | M8 A-coded 8-pin | Same Sky CDM805-08A-FP-F011-67 | DigiKey | 179 | 12.86 | 12.86 |
| J2, J3 | SMA | Samtec SMA-J-P-H-ST-EM1 | C5199907 | 95 | 5.41 | 10.83 |
| FL1 | 21.4 MHz, 15 kHz | ECS Inc. ECS-96SMF21A15 | DigiKey | 990 | 5.91 | 5.91 |
| U5 | ADL5350 | Analog Devices ADL5350ACPZ-R7 | C206667 | 1,806 | 5.65 | 5.65 |
| T1, T2 | 600:600 | Bourns SM-LP-5001E | C840532 | 4,148 | 2.36 | 4.72 |
| U7 | Si4732-A10 | Skyworks SI4732-A10-GSR | C2155558 | 2,601 | 2.73 | 2.73 |
| U9, U10 | PE4259 | pSemi PE4259-63 | C470892 | 47,214 | 1.17 | 2.34 |
| U4 | PSA4-5043+ | Mini-Circuits PSA4-5043+ | C5240848 | 3,996 | 2.17 | 2.17 |
| U6 | MAR-6SM+ | Mini-Circuits MAR-6SM+ | DigiKey or Mini-Circuits | not shown | 2.00 (allowance, price not read) | 2.00 |
| SH1 | Shield frame | Laird BMI-S-203-F | DigiKey | 19,224 | 1.31 | 1.31 |
| U23 | W25Q16JVSSIQ | Winbond W25Q16JVSSIQ | C131025 | 33,515 | 1.26 | 1.26 |
| U8 | Si5351A | Skyworks SI5351A-B-GTR | C504891 | 20,948 | 1.20 | 1.20 |
| U22 | RP2040 | Raspberry Pi RP2040 | C2040 | 63,998 | 1.00 | 1.00 |
| K1 | TLP172AM | Toshiba TLP172AM(TPL,E | C2152276 | 17,009 | 0.80 | 0.80 |
| cover for SH1 | Shield cover | Laird BMI-S-203-C | DigiKey | 49,763 | 0.75 | 0.75 |
| Y2 | 12 MHz, 10 pF | Abracon ABM8-272-T3 | C20625731 | 5,642 | 0.62 | 0.62 |
| C19, C22, C32, C40, C41, C62, C73, C76, C77 | 10uF | Samsung CL21A106KAYNNNE | C15850 | 9,037,343 | 0.07 | 0.62 |
| U28 | 74HC4060 | Nexperia 74HC4060D,653 | C5649 | 2,194 | 0.31 | 0.31 |
| U25 | MCP6002 | Microchip MCP6002T-I/SN | C7377 | 130,153 | 0.30 | 0.30 |
| C17, C20, C21, C23, C36, C71, C80 | 10nF | Murata GRM1885C1H103JA01D | C85973 | 694,147 | 0.04 | 0.25 |
| L12, L14, L15 | 1.8uH | TDK MLF1608A1R8JTD25 | C360705 | 7,830 | 0.08 | 0.23 |
| D4, D21 | PESD5V0F1BL | Nexperia PESD5V0F1BL,315 | C45961 | 36,420 | 0.10 | 0.21 |
| FB1, FB2, FB3, FB4, FB5, FB10, FB11, FB12, FB13, FB14, FB15 | 600R at 100 MHz | Murata BLM18KG601SN1D | C85833 | 1,305,919 | 0.02 | 0.20 |
| J1 | USB-C | Korean Hroparts TYPE-C-31-M-12 | C165948 | 193,487 | 0.19 | 0.19 |
| C18, C25, C26, C27, C28, C35, C63, C72, C78, C79, C81, C82, C83 | 100nF | Yageo CC0603KRX7R9BB104 | C14663 | 32,376,190 | 0.01 | 0.18 |
| L1, L3, L5, L7 | 12nH | Murata LQW18AN12NG00D | C98068 | 70,840 | 0.04 | 0.18 |
| U20 | USBLC6-2SC6 | ST USBLC6-2SC6 | C7519 | 40,338 | 0.18 | 0.18 |
| D5 | BAV99T | Diodes BAV99T-7-F | C161628 | 13,753 | 0.17 | 0.17 |
| U3 | LP5907-3.3 | Texas Instruments LP5907MFX-3.3/NOPB | C80670 | 32,656 | 0.17 | 0.17 |
| L2, L4, L6 | 330nH | Murata LQW18ANR33G00D | C162651 | 19,746 | 0.04 | 0.13 |
| U21 | AP2112K-3.3 | Diodes AP2112K-3.3TRG1 | C23380830 | 77,320 | 0.11 | 0.11 |
| C5, C7, C12, C14 | 130pF | FH 0603CG131J500NT | C327424 | 19,461 | 0.02 | 0.10 |
| C42, C45, C46, C47, C48, C49, C50, C51, C52, C53 | 100nF | Yageo CC0402KRX7R9BB104 | C131394 | 6,371,733 | under 0.01 | 0.10 |
| C10, C29, C33, C34 | 1uF | Samsung CL10B105KA8NNNC | C29936 | 4,243,001 | 0.02 | 0.09 |
| R14, R26, R27, R28, R29, R30, R37, R42, R43, R51, R52, R54, R55, R56, R57, R66, R67 | 10k | Uniroyal 0603WAF1002T5E | C25804 | 45,315,669 | under 0.01 | 0.09 |
| L8, L9 | 47nH | Murata LQW18AN47NG00D | C98076 | 28,559 | 0.04 | 0.09 |
| U26 | SN74LVC2G14 | Texas Instruments SN74LVC2G14DBVR | C19829673 | 32,188 | 0.08 | 0.08 |
| Y1 | 27 MHz, 10 pF | YL XL2EL89CMI-111YLC-27M | C19711726 | 17,873 | 0.08 | 0.08 |
| C8, C9, C11, C30, C31, C64, C70, C74, C75 | 1nF | FH 0603CG102J500NT | C1636 | 35,950 | under 0.01 | 0.07 |
| U27 | SN74LVC1G02 | Texas Instruments SN74LVC1G02DCKR | C113520 | 16,076 | 0.07 | 0.07 |
| L10 | 150nH | Murata LQW18ANR15G00D | C113131 | 17,503 | 0.05 | 0.05 |
| L20 | 6.8nH | Murata LQW18AN6N8C00D | C86136 | 11,808 | 0.05 | 0.05 |
| L13 | 6.8uH | TDK MLF1608E6R8KTA00 | C275364 | 47,739 | 0.04 | 0.04 |
| C24, C37, C38 | 24pF | FH 0603CG240J500NT | C1654 | 84,655 | under 0.01 | 0.02 |
| C43, C44 | 15pF | FH 0603CG150J500NT | C91703 | 359,150 | 0.01 | 0.02 |
| L11 | 2.2uH | FH CMI160808U2R2KT | C284875 | 44,650 | 0.02 | 0.02 |
| SW1 | BOOT | XKB TS-1187A-B-A-B | C318884 | 629,193 | 0.02 | 0.02 |
| R15, R16, R17, R18, R35, R36, R38, R41, R53, R65 | 1k | Uniroyal 0603WAF1001T5E | C21190 | 29,752,503 | under 0.01 | 0.02 |
| C15, C16 | 33pF | Samsung CL10C330JB8NNNC | C1663 | 911,694 | under 0.01 | 0.02 |
| C54, C55 | 1uF | Samsung CL05A105KA5NQNC | C52923 | 11,944,357 | under 0.01 | 0.02 |
| D20 | STATUS green | Everlight 19-217/G7C-AN1P2/6T | C2986030 | 1,514,226 | 0.02 | 0.02 |
| C60, C61 | 2.7pF | FH 0603CG2R7C500NT | C95180 | 141,261 | under 0.01 | 0.02 |
| C6, C13 | 4.7pF | FH 0603CG4R7C500NT | C1669 | 344,259 | under 0.01 | 0.02 |
| D22 | BAT54S | LRC LBAT54SLT1G | C12765 | 333,788 | 0.01 | 0.01 |
| D23 | 1N4148W | Changjiang 1N4148W | C81598 | 2,747,809 | 0.01 | 0.01 |
| R8, R10, R19, R21, R50, R59 | 150R | Uniroyal 0603WAF1500T5E | C22808 | 1,297,917 | under 0.01 | 0.01 |
| R9, R20 | 39R | Uniroyal 0603WAF390JT5E | C23154 | 69,258 | under 0.01 | 0.01 |
| R25, R39, R40 | 4.7k | Uniroyal 0603WAF4701T5E | C23162 | 21,559,711 | under 0.01 | 0.01 |
| D24 | PTT red | Hubei Kento KT-0603R | C2286 | 9,015,688 | under 0.01 | 0.01 |
| R33, R34 | 27R | Uniroyal 0603WAF270JT5E | C25190 | 563,862 | under 0.01 | 0.00 |
| R6, R7 | 47R | Uniroyal 0603WAF470JT5E | C23182 | 874,693 | under 0.01 | 0.00 |
| R22, R24 | 51R | Uniroyal 0603WAF510JT5E | C23197 | 1,734,555 | under 0.01 | 0.00 |
| R58 | 220R | Uniroyal 0603WAF2200T5E | C22962 | 2,672,980 | under 0.01 | 0.00 |
| R61 | 100k | Uniroyal 0603WAF1003T5E | C25803 | 16,164,632 | under 0.01 | 0.00 |
| R31, R32 | 5.1k | Uniroyal 0603WAF5101T5E | C23186 | 11,851,662 | under 0.01 | 0.00 |
| R13 | 1.5k | Uniroyal 0603WAF1501T5E | C22843 | 1,915,389 | under 0.01 | 0.00 |
| R63 | 1M | Uniroyal 0603WAF1004T5E | C22935 | 4,941,089 | under 0.01 | 0.00 |
| R64 | 390R | Uniroyal 0603WAF3900T5E | C23151 | 1,487,135 | under 0.01 | 0.00 |
| R23 | 820R | Uniroyal 0603WAF8200T5E | C23253 | 556,609 | under 0.01 | 0.00 |
| R62 | 130k | Uniroyal 0603WAF1303T5E | C22795 | 279,794 | under 0.01 | 0.00 |
| | | | | | **Total** | **108.75** |

J5, a 2.54 mm pin header (LCSC C492405), is not fitted. `make export BOARD=radio` writes the BOM file for the assembler.
