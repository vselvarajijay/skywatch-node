# Licensing

The hardware design is under [CERN-OHL-P-2.0](hardware/LICENSE). Everything else is under [Apache-2.0](LICENSE). Both let you use, change, make and sell. Copyright 2026 the skywatch-node [contributors](CONTRIBUTORS.md).

| What | Where | License |
|---|---|---|
| Schematic, board, project, symbols, footprints, parts, routing, case, order and builder notes, review brief | `hardware/`, except the two footprints below | [CERN-OHL-P-2.0](hardware/LICENSE) |
| Schematic, board and case images | `docs/images/` | CERN-OHL-P-2.0 |
| Six-layer study board | `docs/six-layer-study/trial/skywatch_receiver.kicad_pcb` | CERN-OHL-P-2.0 |
| Copper layers | `*_Cu.svg` in `docs/rev-d/`, `docs/rf-audit/` and `docs/six-layer-study/` | CERN-OHL-P-2.0 |
| Solder mask images | `docs/rf-audit/after/mask-top.png`, `mask-bottom.png` | CERN-OHL-P-2.0 |
| Files made from the design for downloads and orders | Gerbers, drill files, placement, parts list, schematic PDF, layer images, board renders and 3D model | CERN-OHL-P-2.0 |
| Two footprints from KiCad | `HRO_TYPE-C-31-M-12` and `ESP32-S3-WROOM-1` in `hardware/skywatch.pretty/` | [CC-BY-SA 4.0](hardware/CC-BY-SA-4.0.txt) with [KiCad's exception](https://www.kicad.org/libraries/license/) |
| Firmware, SDKs, scripts, tests and audit | `firmware/`, `sdk/`, `scripts/`, `tests/`, `audit/`, `.github/`, build files | [Apache-2.0](LICENSE) |
| Written documents, check reports, tables and diagrams | `docs/` except the files above, and the documents in the main folder | Apache-2.0 |

The scripts that generate the board are Apache-2.0. The KiCad files they write are CERN-OHL-P-2.0.

If you pass on the hardware design, keep [NOTICE.txt](hardware/NOTICE.txt) and add your changes to [CHANGES.txt](hardware/CHANGES.txt). CERN's [guide](hardware/CERN-OHL-P-2.0-guide.pdf) explains the rest.

Contributions are accepted under the license of the part they change.

## Earlier versions

| From | Hardware license |
|---|---|
| December 24, 2026 | CERN-OHL-P-2.0 |
| December 25, 2026 | Apache-2.0 |
| December 30, 2026 | CERN-OHL-P-2.0 |

Versions released under Apache-2.0 stay available on those terms. That includes the tag `rev-d-review-1` and the archived six-layer study downloads.

## Material from others

### KiCad libraries

By the [KiCad library contributors](https://gitlab.com/kicad/libraries), under CC-BY-SA 4.0 with an [exception](https://www.kicad.org/libraries/license/) that lets designs using them, and files generated from those designs, carry any license. The exception does not cover passing on parts of the library as a collection.

- **Symbols and footprints in the schematic and board.** Those not named `skywatch:` come from KiCad 9.0.9.
- **Two footprints in `skywatch.pretty`**, both changed. The other six were drawn for this project from datasheets.

| Our file | KiCad source | What changed |
|---|---|---|
| `HRO_TYPE-C-31-M-12` | `Connector_USB/USB_C_Receptacle_HRO_TYPE-C-31-M-12` | Renamed. Rear silkscreen line removed, side lines shorter. Pads unchanged |
| `ESP32-S3-WROOM-1` | `RF_Module/ESP32-S3-WROOM-1` | Rewritten with KiCad's 50 pads. 12 thermal via pads, the antenna keepout and the comments removed. New silkscreen and description, tighter courtyard |

- **Part models in the website's 3D file, `assembled.glb`**, and in the renders made from it. They come from [KiCad's 3D library](https://gitlab.com/kicad/libraries/kicad-packages3D), were converted to a mesh, and some were recolored. Bodies not listed here were drawn for this project.

| KiCad library | Models in `assembled.glb` |
|---|---|
| `Capacitor_SMD` | `C_0603_1608Metric`, `C_0805_2012Metric` |
| `Connector_Coaxial` | `SMA_Samtec_SMA-J-P-H-ST-EM1_EdgeMount`, `U.FL_Hirose_U.FL-R-SMT-1_Vertical` |
| `Crystal` | `Crystal_SMD_3225-4Pin_3.2x2.5mm` |
| `Diode_SMD` | `D_SOD-882` |
| `Filter` | `Filter_Mini-Circuits_FV1206` |
| `Inductor_SMD` | `L_0603_1608Metric`, `L_1008_2520Metric` |
| `LED_SMD` | `LED_0603_1608Metric` |
| `Package_SO` | `MSOP-10_3x3mm_P0.5mm`, `SOIC-16_3.9x9.9mm_P1.27mm` |
| `Package_TO_SOT_SMD` | `SOT-23-5`, `SOT-23-6`, `SOT-343_SC-70-4`, `SOT-363_SC-70-6` |
| `RF_Module` | `ESP32-S3-WROOM-1` |
| `Resistor_SMD` | `R_0603_1608Metric` |

### Other files

| What | Where | License |
|---|---|---|
| [Gradle wrapper](https://github.com/gradle/gradle) | `sdk/android/gradlew`, `gradlew.bat`, `gradle/wrapper/` | Apache-2.0 |
| [Geist](https://github.com/vercel/geist-font) and [IBM Plex Mono](https://github.com/IBM/plex) fonts | Website, `vendor/` on the `gh-pages` branch | OFL-1.1 |
| [Lucide](https://lucide.dev) icons | Website, `vendor/` | ISC, with parts from Feather under MIT |
| [three.js](https://threejs.org) | Website, `vendor/` | MIT |
| [CERN-OHL-P v2 guide](hardware/CERN-OHL-P-2.0-guide.pdf) | `hardware/` | By CERN, included as it asks |

The firmware tests download [doctest](https://github.com/doctest/doctest) (MIT) and [opendroneid-core-c](https://github.com/opendroneid/opendroneid-core-c) (Apache-2.0). They are not stored here.

Company and product names belong to their owners. No license here covers them.
