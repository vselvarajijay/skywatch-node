#!/bin/sh
# Render docs/images from the KiCad files. Run it with `make images`.
# Needs the KiCad image that includes the 3D part models.
set -eu

board=hardware/sensor-board/pi_sensor_board.kicad_pcb
schematic=hardware/sensor-board/pi_sensor_board.kicad_sch
images=docs/images
mkdir -p "$images"

for side in top bottom; do
    kicad-cli pcb render --side "$side" --width 1600 --height 600 --zoom 2.2 \
        --background transparent --quality basic --output "$images/board-$side.png" "$board"
done

work=$(mktemp -d)
kicad-cli sch export svg --output "$work" "$schematic"
mv "$work"/*.svg "$images/schematic.svg"
kicad-cli sch export pdf --output "$images/schematic.pdf" "$schematic"
