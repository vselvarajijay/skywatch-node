# Power plane and ground returns at the ESP32-S3

**Keep the stepped cut as a routing trial.** It restores an In2 ground strip along U40, preserves adjacent fill under back-layer signals and leaves all signal and supply traces in place. The circuit, 64 × 88 mm outline, connector row, mounting holes and antenna overhang are unchanged. Confirm the [supply design](power.md) before freezing this copper.

![Three KiCad layouts with actual inner-layer fill and back-layer signal positions](rail-options.svg)

## Why the smaller cut won

The previous board at `da0dd95` includes [23 new perimeter ties](edge-stitching.md). The three variants below use the same components, pad positions, tracks and rules. Only the last includes the ten new ties behind U40. Each passed KiCad DRC and schematic parity.

| In2 layout | South +3V3 area | +3V3 under U40 | In2 GND under U40 | DC drop at U40 / U41 / FB5 input |
|---|---:|---:|---:|---:|
| Previous | 594.00 mm² | 306.56 mm² | 3.13 mm² | 2.05 / 4.93 / 3.19 mV |
| Wide cut | 381.14 mm² | 100.20 mm² | 220.71 mm² | 3.65 / 6.25 / 4.51 mV |
| Stepped cut | 505.60 mm² | 224.98 mm² | 84.48 mm² | 2.24 / 5.04 / 3.30 mV |

The wide cut crosses four back-layer signals. Newly unreferenced centerline lengths are 0.343 mm on `BUTTON_N`, 0.432 mm on `LED1`, 0.430 mm on `S3_RXD` and 0.432 mm on `S3_TXD`. Substantial sections would change from a power reference to GND. DRC alone did not identify this tradeoff.

The stepped cut stays at least 0.46 mm from the projected edges of back signal tracks. No back signal centerline loses In2 fill or changes its reference net. Existing crossings elsewhere, including [aircraft control and C5 signals](../rf-audit/feedback/back-references.csv), remain open for review. The new power edge sits 1.65 mm inside the south edge and 1.65 mm from the west edge beside U40. The upper portion near the converter still comes within 1 mm of the west edge.

## Where the vias went

The ten new GND centers lie at x = 105.5 to 113.5 mm in 2 mm steps, y = 175.8 and 179.8 mm. Both rows contact all four ground fills. The narrow front ground strip near the antenna now has six ties, previously one. A total of 357 of 408 ground vias now connect the two main inner ground regions. This includes 23 new perimeter ties, ten new ties behind U40 and three existing ties brought into the main In2 region by the zone change.

The nearest new annulus is 0.80 mm from `CC1_SENSE`, 1.00 mm from `CC2_SENSE` and 0.90 mm from the antenna area. The radiating end remains outside the board at y = 181–187 mm. [Espressif’s placement guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) recommends ground vias near the antenna and clearance in the enclosure. Check the [remaining housing constraint](../rf-audit/feedback/README.md) with the case, USB cable and three antennas fitted.

## How to reproduce the comparison

Run `make rail-study` with Docker and uv. The [KiCad script](../../scripts/rail_geometry.py) builds both counterfactuals in a temporary project, checks geometry, all DRC severities and parity, and extracts the selected board too. The [solver](../../scripts/rail_copper.py) checks the source PCB hash, rejects missing connections, tests a known sheet resistance and checks node current balance. See [numerical output](rail-copper/study.txt).

- Areas measure zone fill in the south region (y ≥ 150 mm) and within U40’s 18 × 19.5 mm on-board rectangle. They exclude separate pad and via shapes. In1 remains GND throughout the study.
- The DC model uses a 2D resistive mesh per supply layer, with conductance equal to thickness divided by resistivity between adjacent square cells. It uses the [nominal stack](../../scripts/layout.py), 35 µm copper and [20 °C reference copper resistivity](https://nvlpubs.nist.gov/nistpubs/Legacy/circ/nbscircular31e4.pdf#page=33) of 0.017241 mΩ·mm. Via barrel resistance uses the layer-center separation and a thin wall of assumed 20 µm thickness around a 0.30 mm bore. Actual plating is unconfirmed.
- L33 pad 2 supplies the model. Voltages are relative to the R115 feedback tap. The simultaneous loads of 0.50 A at U40 and 0.60 A at U41 use the [external supply sizing figures](power.md). The 0.019 A at FB5 uses [U24’s published draw](https://www.adsbee.aero/wiki/latest/adsbee-1421/m1421/). These are illustrative loads with uniform injection across each land. The table uses a 0.05 mm grid. Refining from 0.10 mm changed each result by less than 0.03 mV.
- The calculation omits ground drop, losses beyond FB5, regulator dynamics, heating, transient loading, manufacturing variation and RF coupling. Compare the two ESP pin voltages with TP23, the feedback tap and local ground under load. Measure reception before claiming an isolation benefit.

## Board evidence

[Geometry delta](rail-copper/geometry.txt) · [ERC](rail-copper/erc.json) · [DRC and parity](rail-copper/drc.json) · [Pin and copper regressions](../../tests/kicad/test_return_paths.py)

| Layer | Before any new ties | First 23 ties | Stepped cut and all 33 ties |
|---|---|---|---|
| Front | [Earlier](copper/skywatch_receiver-F_Cu.svg) | [Perimeter](edge-copper/skywatch_receiver-F_Cu.svg) | [Current](rail-copper/skywatch_receiver-F_Cu.svg) |
| Inner 1 | [Earlier](copper/skywatch_receiver-In1_Cu.svg) | [Perimeter](edge-copper/skywatch_receiver-In1_Cu.svg) | [Current](rail-copper/skywatch_receiver-In1_Cu.svg) |
| Inner 2 | [Earlier](copper/skywatch_receiver-In2_Cu.svg) | [Perimeter](edge-copper/skywatch_receiver-In2_Cu.svg) | [Current](rail-copper/skywatch_receiver-In2_Cu.svg) |
| Back | [Earlier](copper/skywatch_receiver-B_Cu.svg) | [Perimeter](edge-copper/skywatch_receiver-B_Cu.svg) | [Current](rail-copper/skywatch_receiver-B_Cu.svg) |
