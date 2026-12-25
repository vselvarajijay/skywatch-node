#!/bin/sh
# Render docs/images from the KiCad files. Run it with `make images`.
# Needs the KiCad image that includes the 3D part models.
set -eu

board=hardware/skywatch_receiver.kicad_pcb
schematic=hardware/skywatch_receiver.kicad_sch
images=docs/images
mkdir -p "$images"

for side in top bottom; do
    kicad-cli pcb render --side "$side" --width 1200 --height 1500 --zoom 0.94 \
        --background transparent --quality basic --output "$images/board-$side.png" "$board"
done

work=$(mktemp -d)
kicad-cli sch export svg --output "$work" "$schematic"
mv "$work"/*.svg "$images/schematic.svg"
kicad-cli sch export pdf --output "$images/schematic.pdf" "$schematic"
